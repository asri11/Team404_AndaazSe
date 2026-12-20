
import os
import json
import time
import uuid
import mimetypes
import urllib.request
from pathlib import Path
from datetime import datetime, timezone
from groq import Groq

import boto3
from dotenv import load_dotenv

load_dotenv()

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "")

AUDIO_PREFIX = os.getenv("S3_AUDIO_PREFIX", "audio/")
TRANSCRIPT_PREFIX = os.getenv("S3_TRANSCRIPTS_PREFIX", "transcripts/")

LANGUAGE_CODE = os.getenv("TRANSCRIBE_LANGUAGE_CODE", "en-IN")
AUDIO_PIPELINE_PROVIDER = os.getenv(
    "AUDIO_PIPELINE_PROVIDER", "groq"
).lower()

MAX_AUDIO_SIZE_MB = int(os.getenv("MAX_AUDIO_SIZE_MB", "25"))
POLL_INTERVAL = float(os.getenv("TRANSCRIBE_POLL_INTERVAL_SECONDS", "5"))
MAX_WAIT_SECONDS = int(os.getenv("TRANSCRIBE_MAX_WAIT_SECONDS", "600"))

SUPPORTED_FORMATS = {
    "mp3", "mp4", "wav", "m4a", "flac", "ogg", "amr", "webm"
}

SUPPORTED_LANGUAGES = {
    "English": "en-IN",
    "Hindi": "hi-IN",
    "Telugu": "te-IN",
    "Tamil": "ta-IN",
    "Malayalam": "ml-IN"
}


class AudioPipelineError(Exception):
    """Error raised during audio processing."""
    pass


def validate_audio(uploaded_file):
    """Validate the uploaded audio file."""

    if uploaded_file is None:
        raise AudioPipelineError("No audio file was uploaded.")

    filename = getattr(uploaded_file, "name", None)

    if not filename:
        raise AudioPipelineError("Audio filename is missing.")

    file_format = Path(filename).suffix.lower().lstrip(".")

    if file_format not in SUPPORTED_FORMATS:
        raise AudioPipelineError(
            f"Unsupported audio format: {file_format}"
        )

    if hasattr(uploaded_file, "getvalue"):
        audio_bytes = uploaded_file.getvalue()
    elif hasattr(uploaded_file, "read"):
        audio_bytes = uploaded_file.read()
    elif isinstance(uploaded_file, bytes):
        audio_bytes = uploaded_file
    else:
        raise AudioPipelineError("Invalid uploaded file.")

    if not audio_bytes:
        raise AudioPipelineError("The uploaded audio file is empty.")

    max_size = MAX_AUDIO_SIZE_MB * 1024 * 1024

    if len(audio_bytes) > max_size:
        raise AudioPipelineError(
            f"File exceeds the {MAX_AUDIO_SIZE_MB} MB limit."
        )

    return audio_bytes, filename, file_format


def validate_language(language_code):
    """Validate the selected language."""

    valid_codes = list(SUPPORTED_LANGUAGES.values())

    if language_code not in valid_codes:
        raise AudioPipelineError(
            f"Unsupported language: {language_code}"
        )

    return language_code


def generate_object_key(file_format):
    """Generate a unique S3 audio object key."""

    unique_id = uuid.uuid4().hex
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d")

    return (
        f"{AUDIO_PREFIX.rstrip('/')}/"
        f"{timestamp}/"
        f"audio-{unique_id}.{file_format}"
    )


def get_s3_client():
    """Create an S3 client."""

    return boto3.client(
        "s3",
        region_name=AWS_REGION
    )


def get_transcribe_client():
    """Create an Amazon Transcribe client."""

    return boto3.client(
        "transcribe",
        region_name=AWS_REGION
    )


def upload_audio_to_s3(audio_bytes, object_key, file_format):
    """Upload audio to the private S3 bucket."""

    if not S3_BUCKET_NAME:
        raise AudioPipelineError("S3_BUCKET_NAME is not configured.")

    s3 = get_s3_client()

    content_type = mimetypes.guess_type(
        f"audio.{file_format}"
    )[0] or "application/octet-stream"

    s3.put_object(
        Bucket=S3_BUCKET_NAME,
        Key=object_key,
        Body=audio_bytes,
        ContentType=content_type
    )

    return f"s3://{S3_BUCKET_NAME}/{object_key}"


def start_transcription(s3_uri, job_name, file_format, language_code):
    """Start an Amazon Transcribe batch job."""

    transcribe = get_transcribe_client()

    transcribe.start_transcription_job(
        TranscriptionJobName=job_name,
        Media={
            "MediaFileUri": s3_uri
        },
        MediaFormat=file_format,
        LanguageCode=language_code
    )


def wait_for_transcription(job_name):
    """Wait until the transcription job finishes."""

    transcribe = get_transcribe_client()
    start_time = time.monotonic()

    while True:
        response = transcribe.get_transcription_job(
            TranscriptionJobName=job_name
        )

        job = response["TranscriptionJob"]
        status = job["TranscriptionJobStatus"]

        if status == "COMPLETED":
            return job

        if status == "FAILED":
            reason = job.get("FailureReason", "Unknown error")
            raise AudioPipelineError(
                f"Transcription failed: {reason}"
            )

        elapsed = time.monotonic() - start_time

        if elapsed >= MAX_WAIT_SECONDS:
            raise AudioPipelineError(
                f"Transcription timed out. Check job {job_name} later."
            )

        time.sleep(POLL_INTERVAL)


def get_transcript_from_aws(transcript_uri):
    """Download the transcript JSON from AWS managed storage."""

    try:
        with urllib.request.urlopen(transcript_uri, timeout=30) as response:
            output = json.loads(response.read().decode("utf-8"))

    except Exception as error:
        raise AudioPipelineError(
            f"Could not retrieve transcript: {error}"
        )

    transcripts = output.get(
        "results", {}
    ).get("transcripts", [])

    if not transcripts:
        raise AudioPipelineError(
            "Transcript text was not found."
        )

    transcript = transcripts[0].get("transcript", "")

    if not transcript:
        raise AudioPipelineError("Transcript is empty.")

    return transcript, output


def save_transcript_to_s3(output, job_name):
    """Save a copy of the transcript JSON in our S3 bucket."""

    s3 = get_s3_client()

    transcript_key = (
        f"{TRANSCRIPT_PREFIX.rstrip('/')}/"
        f"{job_name}.json"
    )

    s3.put_object(
        Bucket=S3_BUCKET_NAME,
        Key=transcript_key,
        Body=json.dumps(output, ensure_ascii=False).encode("utf-8"),
        ContentType="application/json"
    )

    return transcript_key


def mock_transcription(language_code):
    """Simulate transcription without using AWS."""

    return {
        "transcript": (
            "First, take grated carrots. "
            "Add ghee and cook the carrots. "
            "Then add a little milk and cook "
            "until the carrots become soft."
        ),
        "job_name": f"mock-{uuid.uuid4().hex[:12]}",
        "status": "COMPLETED",
        "s3_uri": None,
        "mode": "mock",
        "language_code": language_code
    }

def transcribe_with_groq(audio_bytes, filename, language_code):
    """Transcribe audio using Groq Whisper."""

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise AudioPipelineError("GROQ_API_KEY is missing.")

    client = Groq(api_key=api_key)

    # Groq expects language codes such as hi, en, te.
    language_map = {
        "en-IN": "en",
        "hi-IN": "hi",
        "te-IN": "te",
        "ta-IN": "ta",
        "ml-IN": "ml"
    }

    groq_language = language_map.get(language_code)

    if not groq_language:
        raise AudioPipelineError(
            f"Unsupported Groq language: {language_code}"
        )

    try:
        result = client.audio.transcriptions.create(
            file=(Path(filename).name, audio_bytes),
            model="whisper-large-v3",
            language=groq_language,
            response_format="json"
        )

        return result.text

    except Exception as e:
        raise AudioPipelineError(
            f"Groq transcription failed: {str(e)}"
        )

def transcribe_audio(uploaded_file, language_code=None):
    """Main function called by the frontend."""

    audio_bytes, filename, file_format = validate_audio(
        uploaded_file
    )

    selected_language = validate_language(
        language_code or LANGUAGE_CODE
    )

    provider = AUDIO_PIPELINE_PROVIDER

    if provider == "mock":
        return mock_transcription(selected_language)

    elif provider == "groq":

        transcript = transcribe_with_groq(
            audio_bytes,
            filename,
            selected_language
        )

        return {
            "transcript": transcript,
            "job_name": f"groq-{uuid.uuid4().hex[:12]}",
            "status": "COMPLETED",
            "s3_uri": None,
            "transcript_s3_key": None,
            "mode": "groq",
            "language_code": selected_language
        }

    elif provider == "aws":

        if not S3_BUCKET_NAME:
            raise AudioPipelineError(
                "S3_BUCKET_NAME is not configured."
            )

        job_name = f"andaaz-{uuid.uuid4().hex}"

        object_key = generate_object_key(file_format)

        s3_uri = upload_audio_to_s3(
            audio_bytes,
            object_key,
            file_format
        )

        start_transcription(
            s3_uri,
            job_name,
            file_format,
            selected_language
        )

        job = wait_for_transcription(job_name)

        transcript_uri = job.get("Transcript", {}).get(
            "TranscriptFileUri"
        )

        if not transcript_uri:
            raise AudioPipelineError(
                "AWS did not return a transcript URL."
            )

        transcript, output = get_transcript_from_aws(
            transcript_uri
        )

        transcript_key = save_transcript_to_s3(
            output,
            job_name
        )

        return {
            "transcript": transcript,
            "job_name": job_name,
            "status": "COMPLETED",
            "s3_uri": s3_uri,
            "transcript_s3_key": transcript_key,
            "mode": "aws",
            "language_code": selected_language
        }

    else:
        raise AudioPipelineError(
            "Invalid provider. Use 'groq', 'aws' or 'mock'."
        )


if __name__ == "__main__":
    print("Andaaz Se Audio Pipeline")
    print("Current mode:", AUDIO_PIPELINE_PROVIDER)
    print("Region:", AWS_REGION)

    print("\nSupported languages:")

    for language, code in SUPPORTED_LANGUAGES.items():
        print(f"{language}: {code}")

    print("\nImport transcribe_audio() to process an uploaded recording.")
