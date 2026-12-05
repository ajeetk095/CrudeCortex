.PHONY: run test lint docker
run:    ; streamlit run app.py
test:   ; python -m pytest -q
lint:   ; ruff check .
docker: ; docker build -t crudecortex . && docker run --env-file .env -p 8501:8501 crudecortex
