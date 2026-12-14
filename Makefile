.PHONY: up down clean migrate

up:
	docker compose up --build -d

down:
	docker compose down

clean:
	docker compose down --volumes --remove-orphans --rmi local

migrate:
	docker compose run --rm migrate
