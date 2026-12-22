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

def meaningful_tokens(value):
    words = re.findall(r"[a-z0-9]+", value.lower())
    stop = {"the", "and", "with", "for", "from", "only", "that", "this", "are", "above", "below", "into", "each", "simple", "clean", "generic", "plain", "image", "scene", "motion"}
    return {word for word in words if len(word) > 2 and word not in stop and not re.fullmatch(r"[a-f0-9]{6,}", word)}

def filename_prompt_score(filename, prompt_text):
    name_tokens = meaningful_tokens(Path(filename).stem)
    prompt_tokens = meaningful_tokens(prompt_text)
    if not name_tokens or not prompt_tokens:
        return 0.0
    overlap = name_tokens & prompt_tokens
    # Score how much of the meaningful filename is explained by the prompt.
    coverage = len(overlap) / len(name_tokens)
    # Small bonus for matching the overall phrase order.
    phrase = re.sub(r"[^a-z0-9]+", " ", Path(filename).stem.lower()).strip()
    prompt_flat = re.sub(r"[^a-z0-9]+", " ", prompt_text.lower())
    phrase_words = [w for w in phrase.split() if len(w) > 2 and not re.fullmatch(r"[a-f0-9]{6,}", w)]
    phrase_match = sum(1 for w in phrase_words if re.search(r"\\b" + re.escape(w) + r"\\b", prompt_flat))
    phrase_coverage = phrase_match / max(1, len(phrase_words))
    return round(coverage * 0.85 + phrase_coverage * 0.15, 3)

if images and prompts and not errors:
    st.subheader("3. Match each image to its original prompt")
    st.info(
        "App filename ke meaningful words ko prompt ke text se compare karke suggestions deti hai. "
        "Har suggested match ko preview karke confirm karein. App upload order ko matching ka proof nahi samajhti."
    )
    prompt_by_number = {p["number"]: p for p in prompts}

    # First reserve exact prompt numbers found in filenames.
    suggestions = {}
    reserved = set()
    for index, image_file in enumerate(images):
        found = None
        for token in re.findall(r"(?<!\\d)(\\d{1,3})(?!\\d)", Path(image_file.name).stem):
            candidate = f"{int(token):03d}"
            if candidate in prompt_by_number and candidate not in reserved:
                found = candidate
                break
        if found:
            suggestions[index] = (found, 1.0, "Filename number")

    # Then globally rank remaining image/prompt pairs by filename-to-prompt wording.
    candidates = []
    for index, image_file in enumerate(images):
        if index in suggestions:
            continue
        for prompt in prompts:
            if prompt["number"] in reserved:
                continue
            score = filename_prompt_score(image_file.name, prompt["prompt"])
            candidates.append((score, index, prompt["number"]))
    used_images = set(suggestions)
    for score, index, number in sorted(candidates, reverse=True):
        if index not in used_images and number not in reserved and score > 0:
            suggestions[index] = (number, score, "Filename words")
            used_images.add(index)
            reserved.add(number)

    # Add exact-number suggestions to reserved set after semantic assignment.
    for index, (number, score, method) in suggestions.items():
        reserved.add(number)

    mapping = {}
    for index, image_file in enumerate(images):
        suggested, score, method = suggestions.get(index, (None, 0.0, "No reliable match"))
        left, middle, right = st.columns([1.1, 1.8, 4])
        with left:
            st.image(image_file, use_container_width=True)
        with middle:
            st.write(f"**Image {index + 1}**")
            st.caption(image_file.name)
            if suggested:
                st.caption(f"Suggested by {method} · match score {score:.0%}")
            else:
                st.warning("No confident filename match")
        with right:
            options = ["— Select prompt —"] + [p["number"] for p in prompts]
            default_index = options.index(suggested) if suggested else 0
            selected = st.selectbox(
                "Confirm original prompt number",
                options,
                index=default_index,
                key=f"pair_{index}_{image_file.name}",
            )
            if selected != "— Select prompt —":
                mapping[index] = selected
                st.caption(prompt_by_number[selected]["prompt"])
        st.divider()

    duplicate_numbers = len(set(mapping.values())) != len(mapping)
    if duplicate_numbers:
        st.error("A prompt number is assigned to more than one image. Each prompt number can be used once.")
    if len(images) != len(prompts):
        st.warning(f"You uploaded {len(images)} images and entered {len(prompts)} prompts. Only confirmed matches will be exported.")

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
