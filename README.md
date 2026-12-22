# RYAN FLOW STUDIO

Streamlit image-generation workspace using Google's Nano Banana 3 through Vertex AI.

Features: single prompt generation, bulk prompts, aspect ratio and resolution controls, optional character reference, gallery, regenerate, individual downloads, and ZIP export with prompt mapping.

## Setup
1. Create a Google Cloud project.
2. Enable billing and Vertex AI API.
3. Create a service account with Vertex AI User role and download its JSON key.
4. Add gcp_project_id and gcp_service_account to Streamlit Secrets.
5. Deploy app.py.

Never commit service-account keys to GitHub. Nano Banana 3 model ID: gemini-nano-banana-3. Location: global. Usage may incur charges.

Run locally: pip install -r requirements.txt && streamlit run app.py
