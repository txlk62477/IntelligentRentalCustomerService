FROM langchain/langgraph-api:3.12

RUN pip install --no-cache-dir 'playwright>=1.50,<2.0' && python -m playwright install --with-deps chromium

# -- Adding local package . --
ADD . /deps/intelligent_customer_service
# -- End of local package . --

# -- Installing all local dependencies --
RUN for dep in /deps/*; do             echo "Installing $dep";             if [ -d "$dep" ]; then                 echo "Installing $dep";                 (cd "$dep" && PYTHONDONTWRITEBYTECODE=1 uv pip install --system --no-cache-dir -c /api/constraints.txt -e .);             fi;         done
# -- End of local dependencies install --
ENV LANGGRAPH_CHECKPOINTER='{"path": "/deps/intelligent_customer_service/src/agent/checkpointer.py:generate_checkpointer"}'
ENV LANGSERVE_GRAPHS='{"customer_service": "/deps/intelligent_customer_service/src/agent/graph/customer_service.py:customer_service_graph", "database_query": "/deps/intelligent_customer_service/src/agent/graph/database_query.py:database_query_graph", "information_collection": "/deps/intelligent_customer_service/src/agent/graph/information_collection.py:information_collection_graph", "rental_recommendation": "/deps/intelligent_customer_service/src/agent/graph/rental_recommendation.py:rental_recommendation_graph", "rental_booking": "/deps/intelligent_customer_service/src/agent/graph/rental_booking.py:rental_booking_graph", "order_cancellation": "/deps/intelligent_customer_service/src/agent/graph/order_cancellation.py:order_cancellation_graph", "order_history": "/deps/intelligent_customer_service/src/agent/graph/order_history.py:order_history_graph", "general_qa": "/deps/intelligent_customer_service/src/agent/graph/general_qa.py:general_qa_graph", "web_search": "/deps/intelligent_customer_service/src/agent/graph/web_search.py:web_search_graph"}'

# -- Ensure user deps didn't inadvertently overwrite langgraph-api
RUN mkdir -p /api/langgraph_api /api/langgraph_runtime /api/langgraph_license && touch /api/langgraph_api/__init__.py /api/langgraph_runtime/__init__.py /api/langgraph_license/__init__.py
RUN PYTHONDONTWRITEBYTECODE=1 uv pip install --system --no-cache-dir --no-deps -e /api
# -- End of ensuring user deps didn't inadvertently overwrite langgraph-api --
# -- Removing build deps from the final image ~<:===~~~ --
RUN pip uninstall -y pip setuptools wheel
RUN rm -rf /usr/local/lib/python*/site-packages/pip* /usr/local/lib/python*/site-packages/setuptools* /usr/local/lib/python*/site-packages/wheel* && find /usr/local/bin -name "pip*" -delete || true
RUN rm -rf /usr/lib/python*/site-packages/pip* /usr/lib/python*/site-packages/setuptools* /usr/lib/python*/site-packages/wheel* && find /usr/bin -name "pip*" -delete || true
RUN uv pip uninstall --system pip setuptools wheel && rm /usr/bin/uv /usr/bin/uvx

WORKDIR /deps/intelligent_customer_service
