.PHONY: up down seed eval test logs clean

# Start all services
up:
	docker-compose up --build -d

# Stop all services
down:
	docker-compose down

# Seed the database (re-run seed.sql)
seed:
	docker-compose exec mysql mysql -u root -p$(MYSQL_ROOT_PASSWORD) nlquery < backend/database/seed.sql

# Run evaluation suite
eval:
	docker-compose exec backend python -m eval.run_evals

# Run tests
test:
	docker-compose exec backend python -m pytest tests/ -v

# View logs
logs:
	docker-compose logs -f

# Clean everything (including volumes)
clean:
	docker-compose down -v --rmi all
