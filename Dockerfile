FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 10001 evaluator && mkdir /app/runs && chown evaluator /app/runs
COPY agenteval agenteval
COPY benchmarks benchmarks
COPY candidates candidates
COPY tests tests
USER evaluator
ENTRYPOINT ["python", "-m", "agenteval"]
CMD ["--help"]
