FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOST=0.0.0.0 PORT=3000 PHISHLENS_LIVE=0
WORKDIR /app
COPY --chown=10001:10001 runtime-lock.txt .
RUN --mount=type=secret,id=proxy_ca if [ -f /run/secrets/proxy_ca ]; then export PIP_CERT=/run/secrets/proxy_ca; fi; python -m pip install --no-cache-dir -r runtime-lock.txt
COPY --chown=10001:10001 server.py page_queue.py page_analysis.py context_checks.py page_fetch.py layout.py features.py rank_context.py predictor.py patterns.py ./
COPY --chown=10001:10001 artifacts/ artifacts/
COPY prepare_model.py ./
RUN python prepare_model.py
COPY --chown=10001:10001 dist/ dist/
COPY --chown=10001:10001 licenses/ licenses/
USER 10001:10001
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=4s --start-period=15s CMD python -c "import os,urllib.request; urllib.request.build_opener(urllib.request.ProxyHandler({})).open('http://127.0.0.1:'+os.environ['PORT']+'/api/health',timeout=3)"
CMD ["python","server.py"]
