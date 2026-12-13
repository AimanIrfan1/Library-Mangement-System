FROM jenkins/jenkins:lts-jdk21
USER root
# Docker CLI + Compose, so Jenkins can build and run containers
COPY --from=docker:cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker:cli /usr/local/libexec/docker/cli-plugins /usr/local/libexec/docker/cli-plugins
