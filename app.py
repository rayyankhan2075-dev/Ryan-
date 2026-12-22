import io, json, re, zipfile
from datetime import datetime
import streamlit as st
from google import genai
from google.genai import types
from google.oauth2 import service_account

st.set_page_config(page_title="RYAN FLOW STUDIO", page_icon="🍌", layout="wide")
st.title("🍌 RYAN FLOW STUDIO")
st.caption("Image generation workspace powered by Google's Nano Banana 3.")

def build_client():
    project = ""
    info = None
    try:
        project = st.secrets.get("gcp_project_id", "")
        info = st.secrets.get("gcp_service_account", None)
    except Exception:
        pass
    with st.sidebar:
        st.header("Google Cloud connection")
        project = st.text_input("Google Cloud Project ID", value=project, key="project_id")
        pasted = st.text_area("Service-account JSON (private)", type="password", height=100,
                              help="Or add credentials in Streamlit Settings > Secrets.")
        connect = st.button("Connect to Nano Banana 3", use_container_width=True)
    if pasted.strip():
        try:
            info = json.loads(pasted)
        except Exception:
            if connect: st.sidebar.error("Invalid JSON format.")
            return None
    if not info or not project:
        return None
    try:
        creds = service_account.Credentials.from_service_account_info(
            dict(info), scopes=["https://www.googleapis.com/auth/cloud-platform"])
        return genai.Client(vertexai=True, project=project, location="global", credentials=creds)
    except Exception as exc:
        if connect: st.sidebar.error(f"Connection failed: {exc}")
        return None

client = build_client()
with st.sidebar:
    st.divider()
    st.subheader("Generation settings")
    ratio = st.selectbox("Aspect ratio", ["16:9", "9:16", "1:1", "4:3", "3:4", "3:2", "2:3", "4:5", "5:4", "21:9"])
    quality = st.selectbox("Resolution", ["1K", "2K", "4K"], index=1)
    count = st.selectbox("Images per prompt", [1, 2, 3, 4])
    st.caption("Model: gemini-nano-banana-3")

def parse_prompts(raw):
    items = []
    for line in raw.splitlines():
        line = line.strip()
        if not line: continue
        m = re.match(r"^(?:(\d{1,4})\s*[|:.)-]\s*)?(.*)$", line)
        text = (m.group(2) or "").strip()
        if text: items.append({"number": m.group(1), "text": text})
    return items

def generate(prompt, ref_bytes=None, ref_mime="image/png"):
    contents = [prompt]
    if ref_bytes:
        contents.append(types.Part.from_bytes(data=ref_bytes, mime_type=ref_mime))
    cfg = types.GenerateContentConfig(
        response_modalities=["IMAGE"],
        image_config=types.ImageConfig(aspect_ratio=ratio, image_size=quality))
    response = client.models.generate_content(
        model="gemini-nano-banana-3", contents=contents, config=cfg)
    for part in response.parts:
        if getattr(part, "inline_data", None) is not None:
            mime = part.inline_data.mime_type or "image/png"
            return part.inline_data.data, ("jpg" if "jpeg" in mime else "png")
    raise RuntimeError("Model returned no image. Check prompt and API access.")

if "results" not in st.session_state: st.session_state.results = []
if "ref_bytes" not in st.session_state: st.session_state.ref_bytes = None
if "ref_mime" not in st.session_state: st.session_state.ref_mime = "image/png"

tab1, tab2, tab3, tab4 = st.tabs(["🎨 Generator", "🖼️ Gallery", "🧍 Character Reference", "⚙️ Setup"])
with tab3:
    st.subheader("Character reference")
    ref = st.file_uploader("Upload your RYAN character image", type=["png","jpg","jpeg","webp"])
    if ref:
        st.session_state.ref_bytes = ref.getvalue()
        st.session_state.ref_mime = ref.type or "image/png"
        st.image(ref, width=220)
    else:
        st.caption("Optional. Upload a reference to guide image generation.")

with tab1:
    st.subheader("Single image")
    prompt = st.text_area("Image prompt", height=150, placeholder="Paste your complete image prompt...")
    if st.button("Generate image", type="primary", disabled=(client is None)):
        if prompt.strip():
            with st.spinner("Generating with Nano Banana 3..."):
                try:
                    data, ext = generate(prompt.strip(), st.session_state.ref_bytes, st.session_state.ref_mime)
                    st.session_state.results.append({"number": None, "version": 1, "prompt": prompt.strip(),
                        "data": data, "ext": ext, "created": datetime.now().isoformat(timespec="seconds")})
                    st.success("Image generated!")
                except Exception as e: st.error(f"Generation failed: {e}")
        else: st.warning("Enter a prompt first.")
    st.divider()
    st.subheader("Bulk generation")
    raw = st.text_area("One prompt per line", height=220,
        placeholder="021 | First full prompt...\n022 | Second full prompt...\n023 | Third full prompt...")
    queue = parse_prompts(raw)
    st.caption(f"{len(queue)} prompt(s) ready")
    if st.button("Generate all prompts", type="primary", disabled=(client is None or not queue)):
        bar = st.progress(0)
        status = st.empty()
        total = len(queue) * count
        done = 0
        for p_idx, item in enumerate(queue, 1):
            number = f"{int(item['number']):03d}" if item["number"] else f"{p_idx:03d}"
            for version in range(1, count + 1):
                status.write(f"Generating {number} · image {version}/{count}")
                try:
                    data, ext = generate(item["text"], st.session_state.ref_bytes, st.session_state.ref_mime)
                    st.session_state.results.append({"number": number, "version": version, "prompt": item["text"],
                        "data": data, "ext": ext, "created": datetime.now().isoformat(timespec="seconds")})
                except Exception as e: st.error(f"{number} image {version}: {e}")
                done += 1
                bar.progress(done / total)
        status.success("Bulk generation finished. Open Gallery.")
    if client is None:
        st.info("Connect Google Cloud credentials in the sidebar. Open Setup for instructions.")

with tab2:
    st.subheader("Generated image gallery")
    if not st.session_state.results:
        st.info("No generated images yet.")
    for rev_idx, item in enumerate(reversed(st.session_state.results)):
        idx = len(st.session_state.results) - rev_idx - 1
        with st.container(border=True):
            a, b = st.columns([1, 2])
            with a: st.image(item["data"], use_container_width=True)
            with b:
                filename = f"{item['number'] or 'SINGLE'}_v{item['version']}.{item['ext']}"
                st.markdown(f"**{filename}**")
                st.write(item["prompt"])
                st.download_button("Download image", data=item["data"], file_name=filename,
                    mime=("image/jpeg" if item["ext"] == "jpg" else "image/png"), key=f"dl_{idx}")
                if st.button("Regenerate this prompt", key=f"regen_{idx}", disabled=(client is None)):
                    with st.spinner("Regenerating..."):
                        try:
                            data, ext = generate(item["prompt"], st.session_state.ref_bytes, st.session_state.ref_mime)
                            st.session_state.results.append({**item, "data": data, "ext": ext, "version": item["version"] + 1,
                                "created": datetime.now().isoformat(timespec="seconds")})
                            st.rerun()
                        except Exception as e: st.error(f"Regeneration failed: {e}")
    if st.session_state.results:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            mapping = []
            for i, item in enumerate(st.session_state.results, 1):
                num = item["number"] or f"{i:03d}"
                name = f"{num}_v{item['version']}.{item['ext']}"
                z.writestr(name, item["data"])
                mapping.append(f"{name}\n{item['prompt']}")
            z.writestr("PROMPT-MAPPING.txt", "\n\n".join(mapping))
        st.download_button("Download all images + prompts (ZIP)", buf.getvalue(),
            file_name="RYAN-FLOW-STUDIO.zip", mime="application/zip", type="primary")

with tab4:
    st.subheader("One-time Google Cloud setup")
    st.markdown("""
1. Open Google Cloud Console and create or select a project.
2. Enable billing and the Vertex AI API.
3. Create a service account and grant it the Vertex AI User role.
4. Create a JSON key and keep it private.
5. Add the Project ID and service-account JSON in Streamlit App Settings > Secrets.
6. Reload this app. You can also paste the JSON in the sidebar for a temporary session.

Required Streamlit Secrets:
- gcp_project_id = your Google Cloud project ID
- gcp_service_account = the full service-account JSON object

Never commit private keys to GitHub. API usage may incur Google Cloud charges; check pricing before bulk generation.
""")
    st.markdown("[Official Nano Banana 3 documentation](https://docs.cloud.google.com/gemini/platform/models/gemini/nano-banana-3)")
