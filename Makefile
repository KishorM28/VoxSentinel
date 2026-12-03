install:
	python -m pip install -r requirements.txt

test:
	pytest -q

run:
	uvicorn src.voiceguard.main:app --reload

docker-run:
	docker compose up --build
