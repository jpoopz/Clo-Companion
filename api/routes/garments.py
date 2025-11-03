"""
Garment Generation API Routes
Structured responses with proper error handling
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any
import sys
from pathlib import Path
import time

# Add modules to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from modules.garment_generator import generate_garment, list_generated_garments, delete_garment
from modules.render_engine import render_preview
from modules.project_manager import open_in_clo
from app.utils.logging import json_log
from app.utils.errors import AppError
from app.utils.repro import create_error_bundle

router = APIRouter(prefix="/api/garments", tags=["Garments"])


class GenerateRequest(BaseModel):
    name: str
    fabric: str = "cotton"
    style: str = "tshirt"
    color: Optional[str] = None
    base_color: Optional[str] = None
    notes: Optional[str] = None
    job_id: Optional[str] = None
    seed: Optional[int] = None


@router.get("/health")
async def health():
    """Health check"""
    return {"ok": True, "service": "Garment Generation API"}


@router.get("/workshop_health")
async def workshop_health():
    """Check if garment workshop is functional"""
    from modules.project_manager import validate_clo_settings

    try:
        clo_validation = validate_clo_settings()

        # Check if templates directory exists
        from pathlib import Path
        templates_dir = Path("templates/garments")
        templates_ok = templates_dir.exists() and list(templates_dir.glob("*.zprj"))

        return {
            "ok": clo_validation["valid"] and templates_ok,
            "clo": {
                "configured": clo_validation["clo_path"] is not None,
                "path_valid": clo_validation["valid"],
                "errors": clo_validation["errors"]
            },
            "templates": {
                "directory_exists": templates_dir.exists(),
                "templates_found": len(templates_ok) if templates_ok else 0,
                "available_templates": clo_validation.get("available_templates", [])
            }
        }
    except Exception as e:
        return {
            "ok": False,
            "error": str(e)
        }


@router.post("/generate")
async def api_generate_garment(req: GenerateRequest):
    """
    Generate a garment with structured error responses.
    
    Returns:
        Success: {ok: true, job_id, garment_id, preview_path, ...}
        Error: {ok: false, error_code, hint, details, job_id}
    """
    start_time = time.time()
    job_id = req.job_id
    
    try:
        # Generate garment
        result = generate_garment(
            name=req.name,
            fabric=req.fabric,
            style=req.style,
            color=req.color,
            base_color=req.base_color,
            notes=req.notes,
            job_id=job_id,
            seed=req.seed
        )
        
        # Generate preview
        preview_path = None
        if result.get("success"):
            try:
                preview_path = render_preview(
                    garment_meta={
                        "name": req.name,
                        "type": req.style,
                        "fabric": req.fabric,
                        "color": req.base_color or req.color
                    },
                    job_id=job_id,
                    seed=req.seed
                )
            except Exception as e:
                # Preview failure is non-fatal
                json_log("WARN", "preview_generation_failed", 
                        job_id=job_id, error=str(e))
        
        elapsed_ms = int((time.time() - start_time) * 1000)
        
        return JSONResponse({
            "ok": True,
            "job_id": result.get("job_id", job_id),
            "seed": result.get("seed"),
            "garment_id": result.get("garment_id"),
            "name": req.name,
            "export_path": result.get("export_path"),
            "texture_path": result.get("texture_path"),
            "front_preview_path": result.get("front_preview_path"),
            "back_preview_path": result.get("back_preview_path"),
            "preview_path": preview_path or result.get("front_preview_path"),  # Backwards compatibility
            "thumbnail_path": result.get("thumbnail_path"),  # Backwards compatibility
            "timings": {
                "total_ms": elapsed_ms
            }
        })
        
    except AppError as e:
        # Structured error response
        elapsed_ms = int((time.time() - start_time) * 1000)
        
        # Create repro bundle
        try:
            bundle_path = create_error_bundle(
                job_id=job_id or "unknown",
                seed=req.seed or 0,
                spec=req.dict(),
                error_code=e.code,
                error_message=str(e),
                stack_trace=str(e.__traceback__)
            )
            json_log("INFO", "repro_bundle_created", job_id=job_id, 
                    bundle_path=str(bundle_path))
        except:
            pass  # Don't fail on bundle creation
        
        return JSONResponse({
            "ok": False,
            "error_code": e.code,
            "hint": e.hint,
            "details": {
                "error": str(e),
                "inputs": req.dict()
            },
            "job_id": job_id,
            "timings": {
                "total_ms": elapsed_ms
            }
        }, status_code=200)  # 200 with ok:false (contract)
        
    except Exception as e:
        # Unexpected error
        elapsed_ms = int((time.time() - start_time) * 1000)
        
        return JSONResponse({
            "ok": False,
            "error_code": "UNKNOWN",
            "hint": f"Unexpected error: {type(e).__name__}",
            "details": {
                "error": str(e),
                "inputs": req.dict()
            },
            "job_id": job_id,
            "timings": {
                "total_ms": elapsed_ms
            }
        }, status_code=200)


@router.get("/list")
async def api_list_garments():
    """List all generated garments"""
    try:
        garments = list_generated_garments()
        return {"ok": True, "garments": garments, "count": len(garments)}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.delete("/delete/{garment_id}")
async def api_delete_garment(garment_id: str):
    """Delete a garment"""
    try:
        result = delete_garment(garment_id)
        return {"ok": result.get("success", False), **result}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.post("/open_in_clo")
async def api_open_in_clo(file_path: str):
    """Open a garment file in CLO 3D"""
    try:
        result = open_in_clo(file_path)
        return {"ok": result.get("success", False), **result}
    except AppError as e:
        return JSONResponse({
            "ok": False,
            "error_code": e.code,
            "hint": e.hint,
            "details": e.details
        }, status_code=200)
    except Exception as e:
        return {"ok": False, "error": str(e)}
