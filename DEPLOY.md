# Deployment preparation

This document prepares the configuration only. No deployment has been performed.

## Hugging Face Spaces (Docker)

1. Create a Space and select **Docker** as its SDK.
2. Put a `README.md` at the Space repository root with this YAML front matter:

   ```yaml
   ---
   title: ResumeLens API
   sdk: docker
   app_port: 7860
   ---
   ```

3. Put the backend `Dockerfile` at the Space repository root and copy `backend/app/` to `app/`, `backend/requirements.txt` to `requirements.txt`, and `backend/requirements-ocr.txt` to `requirements-ocr.txt`. The Dockerfile uses these root-relative paths when building from the project repository; for a Space repository, adjust its `COPY` sources to the paths above. Include `.dockerignore` and any other files referenced by the Docker build.
4. Add `GEMINI_API_KEY` as a Space secret. Set `ALLOWED_ORIGINS` as a Space variable to the exact deployed frontend origin(s), comma-separated. Set other runtime configuration as Space variables as needed. Do not bake secrets into the image.
5. The image listens on port 7860 by default and disables interactive API docs. The Space Docker configuration and `app_port` setting are documented in the [Hugging Face Docker Spaces guide](https://huggingface.co/docs/hub/en/spaces-sdks-docker).
6. Keep OCR optional. The default image does not install `requirements-ocr.txt`. Build with `--build-arg INSTALL_OCR=true` only when scanned-PDF OCR is needed; this adds RapidOCR and ONNX Runtime packages and increases image size (measure the built image for the selected architecture).

Hugging Face currently documents CPU Basic as 2 vCPU and 16 GB RAM and lists no hourly compute price for that hardware. Its Spaces Overview also says Docker Spaces require a paid plan (PRO for a personal account; Team or Enterprise for organizations) to create. Treat this as not a free Docker deployment unless the account's current plan explicitly includes it; check the [Spaces overview](https://huggingface.co/docs/hub/en/spaces-overview) before creating a Space.

## Vercel frontend

1. Import the repository into Vercel and set **Root Directory** to `frontend`.
2. Select Vite (or configure the equivalent project settings): build command `npm run build`, output directory `dist`.
3. Set `VITE_API_URL` to the backend URL and `VITE_USE_MOCK=false` for the deployed application.
4. Add the final Vercel origin to the backend's `ALLOWED_ORIGINS` value.

Vercel describes root directory, build command, and output directory in its [project build configuration documentation](https://vercel.com/docs/deployments/configure-a-build#root-directory) and [Vite framework guide](https://vercel.com/docs/frameworks/frontend/vite). Configure variables through [Vercel project environment variables](https://vercel.com/docs/projects/environment-variables).

## Post-deployment checklist

- Request `/api/health` and confirm `{"status":"ok"}`.
- Run one analysis with a synthetic resume and job description.
- Confirm the browser request succeeds only from the configured Vercel origin.
- Confirm the configured rate limit returns HTTP 429 and a `Retry-After` header.
- Review server logs for request IDs and confirm they contain no resume, job description, or personal data.
