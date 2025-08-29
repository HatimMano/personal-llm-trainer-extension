from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
import asyncio
import hashlib
import json
from pathlib import Path

# Import custom modules
from app.data_processor import DataProcessor
from app.model_trainer import ModelTrainer
from app.model_versioning import ModelVersionManager
#from app.auth import verify_token, get_current_use

app = FastAPI(title="Personal LLM Trainer API", version="1.0.0")

# CORS configuration - Updated for Chrome
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "chrome-extension://*",     # Chrome extensions
        "http://localhost:*",       # Local development
        "http://127.0.0.1:*"       # Alternative localhost
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request/Response Models
class InjectionRequest(BaseModel):
    content: str
    url: str
    title: str
    timestamp: datetime
    metadata: Dict[str, Any] = Field(default_factory=dict)

class InjectionResponse(BaseModel):
    success: bool
    tokensExtracted: int
    newModelVersion: str
    newAccuracy: float
    trainingJobId: Optional[str] = None
    message: str

class ModelRollbackResponse(BaseModel):
    success: bool
    version: str
    accuracy: float
    message: str

# Initialize managers
data_processor = DataProcessor()
model_trainer = ModelTrainer()
version_manager = ModelVersionManager()

@app.post("/api/inject", response_model=InjectionResponse)
async def inject_content(
    request: InjectionRequest,
    background_tasks: BackgroundTasks,
    user_id: str = Depends(get_current_user)
):
    """
    Inject web content for model training
    """
    try:
        # Step 1: Process and validate content
        processed_data = await data_processor.process_content(
            content=request.content,
            url=request.url,
            metadata=request.metadata
        )
        
        if not processed_data.is_valid:
            raise HTTPException(
                status_code=400,
                detail=f"Content validation failed: {processed_data.validation_error}"
            )
        
        # Step 2: Generate training dataset
        dataset = await data_processor.generate_dataset(
            processed_data=processed_data,
            user_id=user_id
        )
        
        # Step 3: Queue training job
        training_job_id = hashlib.md5(
            f"{user_id}-{datetime.utcnow().isoformat()}".encode()
        ).hexdigest()
        
        # Add training to background tasks
        background_tasks.add_task(
            train_model_async,
            user_id=user_id,
            dataset=dataset,
            job_id=training_job_id
        )
        
        # Step 4: Return immediate response
        current_model = await version_manager.get_current_model(user_id)
        
        return InjectionResponse(
            success=True,
            tokensExtracted=processed_data.token_count,
            newModelVersion=f"v{current_model.version}.{current_model.iteration + 1}",
            newAccuracy=current_model.accuracy,  # Will be updated after training
            trainingJobId=training_job_id,
            message="Content processed successfully. Training queued."
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/model/rollback", response_model=ModelRollbackResponse)
async def rollback_model(user_id: str = Depends(get_current_user)):
    """
    Rollback to previous model version
    """
    try:
        result = await version_manager.rollback(user_id)
        
        if not result.success:
            raise HTTPException(
                status_code=400,
                detail=f"Rollback failed: {result.error}"
            )
        
        return ModelRollbackResponse(
            success=True,
            version=result.version,
            accuracy=result.accuracy,
            message=f"Successfully rolled back to {result.version}"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/model/history")
async def get_model_history(
    user_id: str = Depends(get_current_user),
    limit: int = 10
):
    """
    Get model version history
    """
    history = await version_manager.get_history(user_id, limit)
    return {"history": history}

@app.get("/api/training/status/{job_id}")
async def get_training_status(
    job_id: str,
    user_id: str = Depends(get_current_user)
):
    """
    Get training job status
    """
    status = await model_trainer.get_job_status(job_id, user_id)
    return status

async def train_model_async(user_id: str, dataset: dict, job_id: str):
    """
    Asynchronous model training task
    """
    try:
        # Train the model
        result = await model_trainer.train_incremental(
            user_id=user_id,
            dataset=dataset,
            job_id=job_id
        )
        
        # Evaluate new model
        evaluation = await model_trainer.evaluate_model(
            user_id=user_id,
            model_version=result.version
        )
        
        # Compare with previous version
        should_update = await version_manager.should_update_model(
            user_id=user_id,
            new_accuracy=evaluation.accuracy,
            new_version=result.version
        )
        
        if should_update:
            # Update to new model
            await version_manager.update_current_model(
                user_id=user_id,
                version=result.version,
                accuracy=evaluation.accuracy,
                metadata=result.metadata
            )
        else:
            # Keep previous model, archive this attempt
            await version_manager.archive_failed_attempt(
                user_id=user_id,
                version=result.version,
                reason="Lower accuracy than current model"
            )
            
    except Exception as e:
        print(f"Training failed for job {job_id}: {str(e)}")
        await model_trainer.mark_job_failed(job_id, str(e))
