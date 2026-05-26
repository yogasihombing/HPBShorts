PROJECT_NAME ?= hpb_ai_video
COMPOSE ?= docker compose -p $(PROJECT_NAME) -f docker-compose.yml -f docker-compose.prod.yml

.PHONY: docker-build docker-up docker-down docker-logs docker-health docker-smoke test-backend test-frontend test-e2e docker-ps

docker-build:
	$(COMPOSE) build

docker-up:
	$(COMPOSE) up -d

docker-down:
	$(COMPOSE) down --remove-orphans

docker-ps:
	$(COMPOSE) ps

docker-logs:
	$(COMPOSE) logs -f --tail=200

docker-health:
	curl -fsS http://localhost:8080/api/health/live && echo
	curl -fsS http://localhost:8080/api/health/ready && echo

docker-smoke:
	SMOKE_BASE_URL=http://localhost:8080 python3 scripts/smoke_ai_video.py

test-backend:
	python3 -m py_compile app.py scripts/init_db.py scripts/check_db.py scripts/smoke_ai_video.py
	./.venv/bin/python -m unittest discover -s tests -p 'test_*.py'

test-frontend:
	cd dashboard && npm run build

test-e2e:
	cd dashboard && npm run test:e2e
