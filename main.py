import os
import json
import uvicorn
from fastapi import FastAPI, UploadFile, File, HTTPException
from pypdf import PdfReader
import requests
from pydantic import BaseModel
from typing import List, Optional

app = FastAPI(title="Neuram Technical Assessment")

#API KEYS 
OPENROUTER_API_KEY = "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"
TAVILY_API_KEY = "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"

#MODEL OUTPUT 
class ResumeSummary(BaseModel):
    name: str
    location: str
    work_experience_summary: str

# TASK 1: PROCESS CV 
@app.post("/process-cv", response_model=ResumeSummary)
async def process_cv(file: UploadFile = File(...)):
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="File must be a PDF")

    try:
        # 1. Extract Text
        reader = PdfReader(file.file)
        text = ""
        for page in reader.pages:
            text += page.extract_text() or ""
        
        # 2. Call LLM
        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json"
        }
        
        prompt = f"""
        You are an expert resume parser. Extract the following information from the resume text below and return strictly valid JSON.
        Required JSON keys: "name", "location", "work_experience_summary".
        
        RESUME TEXT:
        {text[:3500]}
        """
        
        data = {
            "model": "mistralai/mistral-7b-instruct:free",
            "messages": [{"role": "user", "content": prompt}]
        }

        response = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
        result = response.json()
        
        if "choices" not in result:
             raise HTTPException(status_code=500, detail=f"LLM Error: {result}")

        content = result['choices'][0]['message']['content']
        # Cleaning JSON 
        clean_json = content.replace("```json", "").replace("```", "").strip()
        
        return json.loads(clean_json)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# === TASK 2: NEWS SEARCH ===
@app.get("/news-search")
async def news_search(query: str):
    url = "https://api.tavily.com/search"
    payload = {
        "api_key": TAVILY_API_KEY,
        "query": query,
        "topic": "news",
        "max_results": 5
    }

    try:
        response = requests.post(url, json=payload)
        data = response.json()
        
        articles = []
        for item in data.get("results", []):
            articles.append({
                "title": item.get("title"),
                "summary": item.get("content"),
                "source": item.get("url"),
                "date": item.get("published_date")
            })
            
        return {"search_area": query, "articles": articles}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)