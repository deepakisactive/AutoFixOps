#!/bin/bash
# Start AutoFixOps Streamlit Dashboard
source .venv/bin/activate
echo "Starting AutoFixOps Streamlit Dashboard on port 8501..."
streamlit run frontend/app.py --server.port 8501 --server.address 0.0.0.0

