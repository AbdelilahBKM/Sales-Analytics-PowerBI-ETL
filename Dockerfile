# Base image
FROM python:3.11-slim

# Working directory
WORKDIR /etl

# Copy Requirements
COPY requirements.txt .

# Install Dependencies
RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

# Copy pipeline
COPY ETL/pipeline.py .

# Commande
CMD ["python", "pipeline.py"]
