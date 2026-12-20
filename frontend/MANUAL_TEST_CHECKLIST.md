# Andaaz Se — Manual UI Test Checklist

Use this checklist before demos or after integrating teammates' backend modules.

## 1. Understandability (Outside-the-Team Check)
- [ ] Open the **Home** page: Can someone who has never heard of the project understand in 10 seconds what **Andaaz Se** does?
- [ ] Are all labels free of internal jargon (e.g., explains *andaaz se* / estimated measurements clearly)?
- [ ] Are the 4 workflow steps clear on the Home page?

## 2. Empty & Error States
- [ ] Visit **Create Recipe** with nothing uploaded: Verify the friendly info box explains how to upload, record, or choose a sample.
- [ ] Click **Transcribe & Generate Recipe** before adding audio: Verify a yellow warning appears (and no Python traceback).
- [ ] Visit **Recipe Result** before generating a recipe: Verify the empty state offers **Go to Create Recipe** and **Load Sample Recipe (Dal Tadka)**.
- [ ] Turn OFF **Use Mock Backend** in the sidebar when teammates' modules aren't present yet: Verify a warning appears in the sidebar and clicking **Transcribe & Generate Recipe** shows a clear red error message instead of crashing.

## 3. Audio Upload & Visual Note / Photo Input
- [ ] Upload a `.wav` / `.mp3` / `.m4a` file on **Create Recipe**: Verify the audio player appears and plays back.
- [ ] Upload 1–2 kitchen photos (`.png` / `.jpg`): Verify thumbnail previews render cleanly.
- [ ] Enter measurement notes (e.g., `"1 steel katori = 150 ml"`).
- [ ] Alternatively, choose **Sample 1** or **Sample 2** from the built-in sample selector.

## 4. Processing Status & Transcript Preview
- [ ] Click **Transcribe & Generate Recipe**: Verify the expandable status box shows `Step 1/2: Transcribing audio...` followed by `Step 2/2: Generating structured recipe...`, then completes.
- [ ] Check **Transcript Preview**: Verify language, confidence, and duration metrics display, and the transcript text is editable.
- [ ] Edit a word in the transcript and click **Regenerate Recipe from Edited Transcript**: Verify the recipe updates.

## 5. Recipe Display, Editable Quantities & Export/Save
- [ ] Open **Recipe Result** (or scroll to Section 4): Verify title, description, servings, prep time, and cook time display.
- [ ] Check **Review & Edit Quantities**: Verify uncertain (*andaaz se*) ingredients are highlighted with `"Estimated"` and original spoken phrases.
- [ ] Edit an uncertain quantity (e.g., change `"1"` `"katori"` to `"180"` `"g"`): Verify the Ingredients list and Copyable Markdown update immediately and show `(confirmed)`.
- [ ] Uncheck **Show only uncertain ('andaaz se') ingredients**: Verify exact ingredients also become editable.
- [ ] Click **Reset Quantities to Original**: Verify quantities revert cleanly.
- [ ] Click **Download Markdown (.md)** and **Download JSON (.json)**: Verify both files download with the updated quantities.
- [ ] Expand **Copyable Recipe Text (Markdown)** and click the copy icon in the top-right corner of the code block.
- [ ] Click **Save Recipe**: Verify a green confirmation appears with a `Reference ID`.
