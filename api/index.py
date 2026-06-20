# pyrefly: ignore [missing-import]
from fastapi import FastAPI, HTTPException
# pyrefly: ignore [missing-import]
from fastapi.middleware.cors import CORSMiddleware
# pyrefly: ignore [missing-import]
from pydantic import BaseModel
import sys
import os

# Adjust sys.path so we can import modules from the parent directory
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from nlp_to_c1 import nlp_to_code, run_generated_code
except ImportError as e:
    # Fallback/logging for debugging import errors in serverless environment
    print(f"Import Error: {e}")
    nlp_to_code = None
    run_generated_code = None

app = FastAPI(title="AiCodeX API", description="API for English/Hinglish to Multi-Language Transpilation")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class TranslationRequest(BaseModel):
    lines: list[str]
    language: str

class RunRequest(BaseModel):
    code: str
    language: str

@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "imported": nlp_to_code is not None
    }

@app.post("/api/translate")
def translate(req: TranslationRequest):
    if nlp_to_code is None:
        raise HTTPException(status_code=500, detail="Translator modules not loaded correctly on backend.")
    try:
        code = nlp_to_code(req.lines, req.language)
        return {"code": code}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/run")
def run_code(req: RunRequest):
    if run_generated_code is None:
        raise HTTPException(status_code=500, detail="Execution modules not loaded correctly on backend.")
    try:
        # Gracefully handle sandbox limitations on serverless Vercel (no gcc)
        if req.language.lower() == 'c':
            # Check if gcc exists in system path
            import shutil
            if not shutil.which("gcc"):
                return {
                    "output": "C compilation and execution is not supported in the Vercel serverless environment (gcc is missing), but you can copy the generated code and compile it locally!"
                }
        
        output = run_generated_code(req.language, req.code)
        return {"output": output}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
