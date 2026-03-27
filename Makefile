build:
	docker compose -f docker-swarm.yaml build 

deploy:
	export $$(grep -v '^#' .env | xargs) && \
	docker stack deploy -c docker-swarm.yaml hackathon

stop:
	docker stack rm hackathon

diskclean:
	docker volume rm -f hackathon_db_data
