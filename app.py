import io
import re
import zipfile
from pathlib import Path

import streamlit as st
from PIL import Image

st.set_page_config(page_title="RYAN IMAGE ORGANIZER", page_icon="🖼️", layout="wide")
st.title("RYAN IMAGE ORGANIZER")
st.caption("Match manually downloaded Google Flow images with their original prompts and export using the original 3-digit prompt numbers.")

st.subheader("1. Upload Flow images")
images = st.file_uploader(
    "Select all downloaded images",
    type=["jpg", "jpeg", "png", "webp"],
    accept_multiple_files=True,
)

st.subheader("2. Paste original prompts")
st.write("One prompt per line. Use the original prompt number, followed by | and the prompt text.")
raw_prompts = st.text_area(
    "Bulk prompts",
    height=230,
    placeholder="001 | First image prompt...\n012 | Second image prompt...\n223 | Third image prompt...",
)

def parse_prompts(raw):
    prompts, errors, seen = [], [], set()
    for line_number, line in enumerate(raw.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        match = re.match(r"^(\d{1,3})\s*(?:[|:;\-]\s*|\s+)(.+?)\s*$", line)
        if not match:
            errors.append(f"Line {line_number}: use '001 | prompt text' format.")
            continue
        number = f"{int(match.group(1)):03d}"
        if number in seen:
            errors.append(f"Duplicate prompt number: {number}.")
            continue
        seen.add(number)
        prompts.append({"number": number, "prompt": match.group(2).strip()})
    return prompts, errors

prompts, errors = parse_prompts(raw_prompts)
for error in errors:
    st.error(error)

if images and prompts and not errors:
    st.subheader("3. Match each image to its real prompt")
    st.info(
        "App pehle image filename mein prompt number dhoondti hai. "
        "Agar number nahi milta, upload order se suggestion deti hai. "
        "Har pairing ko export se pehle check karna zaroori hai."
    )
    prompt_by_number = {p["number"]: p for p in prompts}
    used_suggestions = set()
    mapping = {}

    for index, image_file in enumerate(images):
        filename_numbers = re.findall(r"(?<!\d)(\d{1,3})(?!\d)", Path(image_file.name).stem)
        suggested = None
        for token in filename_numbers:
            candidate = f"{int(token):03d}"
            if candidate in prompt_by_number and candidate not in used_suggestions:
                suggested = candidate
                break
        if suggested is None:
            suggested = next(
                (p["number"] for p in prompts if p["number"] not in used_suggestions),
                prompts[min(index, len(prompts) - 1)]["number"],
            )
        used_suggestions.add(suggested)

        left, middle, right = st.columns([1.1, 1.8, 4])
        with left:
            st.image(image_file, use_container_width=True)
        with middle:
            st.write(f"**Image {index + 1}**")
            st.caption(image_file.name)
        with right:
            options = ["— Do not export —"] + [p["number"] for p in prompts]
            selected = st.selectbox(
                "Original prompt number",
                options,
                index=options.index(suggested),
                key=f"pair_{index}_{image_file.name}",
            )
            if selected != "— Do not export —":
                mapping[index] = selected
                st.caption(prompt_by_number[selected]["prompt"])
        st.divider()

    duplicate_numbers = len(set(mapping.values())) != len(mapping)
    if duplicate_numbers:
        st.error("A prompt number is assigned to more than one image. Each prompt number can be used once.")
    if len(images) != len(prompts):
        st.warning(f"You uploaded {len(images)} images and entered {len(prompts)} prompts. Only matched images will be exported.")

    if st.button("4. Create Final Output", type="primary", disabled=not mapping or duplicate_numbers):
        st.session_state["final_mapping"] = mapping
        st.session_state["final_images"] = images
        st.session_state["final_prompts"] = prompts

if "final_mapping" in st.session_state:
    st.subheader("Final matched rows")
    final_mapping = st.session_state["final_mapping"]
    final_images = st.session_state["final_images"]
    final_prompts = {p["number"]: p["prompt"] for p in st.session_state["final_prompts"]}

    for index, number in sorted(final_mapping.items(), key=lambda item: int(item[1])):
        image_col, prompt_col = st.columns([1, 4])
        with image_col:
            st.image(final_images[index], use_container_width=True)
            st.write(f"**{number}.jpg**")
        with prompt_col:
            st.write(f"**Original Prompt {number}**")
            st.write(final_prompts[number])
        st.divider()

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        prompt_index = []
        for index, number in sorted(final_mapping.items(), key=lambda item: int(item[1])):
            uploaded = final_images[index]
            try:
                converted = Image.open(io.BytesIO(uploaded.getvalue())).convert("RGB")
                image_bytes = io.BytesIO()
                converted.save(image_bytes, format="JPEG", quality=95)
                archive.writestr(f"{number}.jpg", image_bytes.getvalue())
            except Exception:
                archive.writestr(f"{number}{Path(uploaded.name).suffix.lower()}", uploaded.getvalue())
            prompt_index.append(f"{number} | {final_prompts[number]}")
        archive.writestr("PROMPT-MATCHING.txt", "\n\n".join(prompt_index))

    st.download_button(
        "Download Final Images ZIP",
        data=output.getvalue(),
        file_name="RYAN-FINAL-IMAGES.zip",
        mime="application/zip",
        type="primary",
    )

st.caption(
    "Important: App image ke pixels se original prompt khud identify nahi kar sakti. "
    "Filename number ya upload order se suggestion deti hai. Final output se pehle matching verify karein."
)
