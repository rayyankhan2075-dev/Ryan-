# RYAN IMAGE ORGANIZER

A Streamlit app for pairing manually downloaded Google Flow images with their original numbered prompts.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## How to use
1. Upload all manually downloaded Google Flow images.
2. Paste one original prompt per line, for example: `001 | Your prompt text`.
3. Check each suggested image-to-prompt match and change it if needed.
4. Click **Create Final Output**.
5. Download the ZIP. Images use the prompt's original 3-digit number, such as `001.jpg`, `012.jpg`, and `223.jpg`.

The ZIP also contains `PROMPT-MATCHING.txt` with the exact prompt assigned to each image.

## Matching limitation
An image file does not normally contain the prompt that created it. The app suggests matches from numbers in filenames; if there is no number, it uses upload order as a suggestion. Review every pairing before export.
