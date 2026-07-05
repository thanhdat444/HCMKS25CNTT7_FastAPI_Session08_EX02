from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

app = FastAPI(title="Asset Management & Allocation API", version="1.0")

assets_db = [
    {"id": 1, "serial_number": "SN-MAC-01", "model": "MacBook Pro M3", "stock_available": 5, "status": "READY"},
    {"id": 2, "serial_number": "SN-DELL-02", "model": "Dell UltraSharp 27", "stock_available": 10, "status": "READY"},
    {"id": 3, "serial_number": "SN-THINK-03", "model": "ThinkPad X1 Carbon", "stock_available": 0, "status": "REPAIRING"}
]

allocations_db = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12
    }
]

asset_id_counter = 4
allocation_id_counter = 2

ALLOWED_STATUSES = ["READY", "ALLOCATED", "REPAIRING", "SCRAPPED"]

class AssetCreate(BaseModel):
    serial_number: str = Field(..., min_length=1)
    model: str = Field(..., min_length=2, max_length=255)
    stock_available: int = Field(..., ge=0)
    status: str

class AssetUpdate(BaseModel):
    serial_number: str | None = None
    model: str | None = Field(None, min_length=2, max_length=255)
    stock_available: int | None = Field(None, ge=0)
    status: str | None = None

class AllocationCreate(BaseModel):
    asset_id: int
    employee_email: str
    allocated_quantity: int = Field(..., gt=0)
    start_date: str = Field(..., min_length=10, max_length=10)
    duration_months: int = Field(..., ge=1, le=12)

@app.post("/assets", status_code=status.HTTP_201_CREATED)
def create_asset(asset: AssetCreate):
    global asset_id_counter
    
    if asset.status not in ALLOWED_STATUSES:
        raise HTTPException(status_code=400, detail=f"Status phải thuộc {ALLOWED_STATUSES}")
        
    if any(a["serial_number"] == asset.serial_number for a in assets_db):
        raise HTTPException(status_code=400, detail="Serial number already exists")
    
    new_asset = asset.model_dump()
    new_asset["id"] = asset_id_counter
    assets_db.append(new_asset)
    asset_id_counter += 1
    return new_asset


@app.get("/assets")
def get_assets(keyword: str | None = None, status: str | None = None, min_stock: int | None = None):
    filtered_assets = assets_db
    
    if keyword:
        keyword_lower = keyword.lower()
        filtered_assets = [
            a for a in filtered_assets 
            if keyword_lower in a["model"].lower() or keyword_lower in a["serial_number"].lower()
        ]
        
    if status:
        filtered_assets = [a for a in filtered_assets if a["status"] == status]
        
    if min_stock is not None:
        filtered_assets = [a for a in filtered_assets if a["stock_available"] >= min_stock]
        
    return filtered_assets


@app.get("/assets/{asset_id}")
def get_asset_detail(asset_id: int):
    for a in assets_db:
        if a["id"] == asset_id:
            return a
    raise HTTPException(status_code=404, detail="Asset not found")


@app.put("/assets/{asset_id}")
def update_asset(asset_id: int, asset_data: AssetUpdate):
    for a in assets_db:
        if a["id"] == asset_id:
            if asset_data.status and asset_data.status not in ALLOWED_STATUSES:
                raise HTTPException(status_code=400, detail=f"Status phải thuộc {ALLOWED_STATUSES}")
                
            if asset_data.serial_number:
                if any(other["serial_number"] == asset_data.serial_number and other["id"] != asset_id for other in assets_db):
                    raise HTTPException(status_code=400, detail="Serial number already exists on another asset")
            
            update_dict = asset_data.model_dump(exclude_unset=True)
            for key, value in update_dict.items():
                a[key] = value
            return a
            
    raise HTTPException(status_code=404, detail="Asset not found")


@app.delete("/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(asset_id: int):
    global assets_db
    for i, a in enumerate(assets_db):
        if a["id"] == asset_id:
            del assets_db[i]
            return
    raise HTTPException(status_code=404, detail="Asset not found")


@app.post("/allocations", status_code=status.HTTP_201_CREATED)
def create_allocation(alloc: AllocationCreate):
    global allocation_id_counter
    
    email = alloc.employee_email
    if "@" not in email or "." not in email.split("@")[-1] or email.startswith("@") or email.endswith("."):
        raise HTTPException(status_code=400, detail="Định dạng email không hợp lệ")

    target_asset = None
    for a in assets_db:
        if a["id"] == alloc.asset_id:
            target_asset = a
            break
            
    if not target_asset:
        raise HTTPException(status_code=404, detail="Asset assigned to this allocation does not exist")
        
    if target_asset["status"] != "READY":
        raise HTTPException(status_code=400, detail="Asset is not READY for allocation")
        
    if alloc.allocated_quantity > target_asset["stock_available"]:
        raise HTTPException(
            status_code=400, 
            detail=f"Số lượng yêu cầu vượt quá tồn kho hiện tại ({target_asset['stock_available']})"
        )
        
    target_asset["stock_available"] -= alloc.allocated_quantity
    
    if target_asset["stock_available"] == 0:
        target_asset["status"] = "ALLOCATED"
        
    new_alloc = alloc.model_dump()
    new_alloc["id"] = allocation_id_counter
    allocations_db.append(new_alloc)
    allocation_id_counter += 1
    
    return new_alloc


@app.get("/allocations")
def get_allocations():
    return allocations_db