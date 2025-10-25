# main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, EmailStr
from passlib.context import CryptContext
import asyncpg
import os
from dotenv import load_dotenv
from uuid import uuid4
from datetime import datetime
import jwt
from datetime import datetime, timedelta
from fastapi import Depends, Header

# Secret key (keep it safe!)
JWT_SECRET = "AnshuWorkingOnResonic"
JWT_ALGORITHM = "HS256"
JWT_EXP_MINUTES = 30  # token expiry




#################################################################################################################################
#Create-user
# Load environment variables
load_dotenv()

# Database config
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "your_db_password")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "resonic")


DATABASE_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# Initialize FastAPI
app = FastAPI()

# Using PBKDF2 
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

@app.on_event("startup")
async def startup():
    app.state.db_pool = await asyncpg.create_pool(dsn=DATABASE_URL, min_size=1, max_size=10)

@app.on_event("shutdown")
async def shutdown():
    await app.state.db_pool.close()


# ------------------------------------------------
#                 Pydantic Models
# ------------------------------------------------
# User input schema
class UserCreate(BaseModel):
    org_id: str
    member_email: EmailStr
    member_firstname: str
    member_lastname: str
    member_password: str
    member_status: bool = False
    recruiter_access: bool = True
    org_admin: bool = False
    super_admin: bool = False
    


class LoginRequest(BaseModel):
    member_email: EmailStr
    member_password: str


class UserUpdate(BaseModel):
    org_id: str
    member_id: str
    member_status: bool 
    recruiter_access: bool
    org_admin: bool
    super_admin: bool
    delete:bool
    


class CreatePosting(BaseModel):
    status: bool = False
    filename: str
    title: str
    min_salary: int
    max_salary: int
    salary_duration: str
    org_name: str
    jd_id: str
    skillW: int
    certificationW: int
    expW: int
    qualW: int
    projectsW: int
    application_count: int = 0
    deleted: bool = False




class delete_Posting(BaseModel):
    posting_id: str


class addOrganization(BaseModel):
    orgName:str
    orgAdminEmail: EmailStr
    org_industry: str
    org_strength: int
    org_revenue: int
    lisence_count: int
    lisence_type: str
    orgadmin: bool = True
    member_firstname: str
    member_status: bool = False
    member_lastname: str
    member_password: str
    recruiter_access: bool = False
    super_admin: bool = False
    deleted: bool = False
    



# ------------------------------------------------
#              Password Utilities and JWT
# ------------------------------------------------

async def get_current_user(authorization: str = Header(...)):
    """Extract token from header and verify"""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")
    token = authorization.split(" ")[1]
    payload = verify_jwt_token(token)
    return payload  # {'member_id': ..., 'org_id': ...}




def create_jwt_token(member_id: str, org_id: str):
    payload = {
        "member_id": member_id,
        "org_id": org_id,
        "exp": datetime.utcnow() + timedelta(minutes=JWT_EXP_MINUTES)
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token



def verify_jwt_token(token: str):
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")



# Password hashing (PBKDF2)
def hash_password(password: str) -> str:
    """Hashing the password using PBKDF2-SHA256 (no 72-byte limit)"""
    return pwd_context.hash(password)




def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a password against the stored hash."""
    return pwd_context.verify(plain_password, hashed_password)



# ------------------------------------------------
#                Create User Endpoint
# ------------------------------------------------
# Create user endpoint

@app.post("/create-user")
async def create_user(user: UserCreate, current_user: dict = Depends(get_current_user)):
    pool = app.state.db_pool

    try:
        async with pool.acquire() as conn:
            # ------------------------------
            # Check if current_user is org_admin
            # ------------------------------
            admin_check = await conn.fetchrow(
                """
                SELECT org_admin
                FROM res_access
                WHERE member_id = $1 AND deleted = FALSE
                """,
                current_user["member_id"]
            )
            if not admin_check or not admin_check["org_admin"]:
                raise HTTPException(status_code=403, detail="Access denied: only org_admin can create users")

            # ------------------------------
            # Check if new user already exists
            # ------------------------------
            existing = await conn.fetchrow(
                "SELECT member_email FROM res_access WHERE member_email = $1 AND deleted = FALSE",
                user.member_email
            )
            if existing:
                raise HTTPException(status_code=400, detail="User already exists")

            # ------------------------------
            # Create new user password
            # ------------------------------
            member_id = str(uuid4())
            hashed_password = hash_password(user.member_password)

            await conn.execute("""
                INSERT INTO res_access (
                    member_id, org_id, member_email, member_firstname, member_lastname,
                    member_password, member_status, recruiter_access, org_admin, super_admin, access_by,
                    crdatetime, deleted
                ) VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, FALSE
                )
            """,
            member_id,
            current_user["org_id"],
            user.member_email,
            user.member_firstname,
            user.member_lastname,
            hashed_password,
            user.member_status,
            user.recruiter_access,
            user.org_admin,
            user.super_admin,
            current_user["member_id"],  # access_by set to current logged-in org_admin
            datetime.utcnow()
            )

            return {
                "message": "User created successfully",
                "member_id": member_id,
                "email": user.member_email,
                "created_by": current_user["member_id"]
            }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ------------------------------------------------
#             ✅ Login Endpoint (new)
# ------------------------------------------------
@app.post("/login")
async def login_user(login_data: LoginRequest):
    query = """
    SELECT member_id, org_id, member_password 
    FROM res_access
    WHERE member_email = $1
    """

    async with app.state.db_pool.acquire() as conn:
        user = await conn.fetchrow(query, login_data.member_email)

        if not user or not verify_password(login_data.member_password, user["member_password"]):
            raise HTTPException(status_code=401, detail="Invalid email or password")

        # ✅ Create JWT token
        token = create_jwt_token(str(user["member_id"]), str(user["org_id"]))

        return {
            "status": "success",
            "member_id": str(user["member_id"]),
            "org_id": str(user["org_id"]),
            "access_token": token
        }








# ------------------------------------------------
#             ✅ Update Access (new)
# ------------------------------------------------



@app.put("/updateAccess")
async def updateAccess(user: UserUpdate, current_user: dict = Depends(get_current_user)):
    pool = app.state.db_pool

    try:
        async with pool.acquire() as conn:
            # ------------------------------
            # Check if current_user is org_admin
            # ------------------------------
            admin_check = await conn.fetchrow(
                """
                SELECT org_admin
                FROM res_access
                WHERE member_id = $1 AND deleted = FALSE
                """,
                current_user["member_id"]
            )
            if not admin_check or not admin_check["org_admin"]:
                raise HTTPException(status_code=403, detail="Access denied: only org_admin can update user access")

            # ------------------------------
            # Check if new user already exists
            # ------------------------------
            existing = await conn.fetchrow(
                "SELECT member_id FROM res_access WHERE member_id = $1 AND deleted = FALSE",
                user.member_id
            )
            if existing:
                    
                # ------------------------------
                # update user access
                # ------------------------------
                

                await conn.execute("""
                    Update res_access set recruiter_access = $1, org_admin= $2, super_admin=$3, access_by = $4, member_status= $5, deleted = $6 where member_id = $7""",
                user.recruiter_access,
                user.org_admin,
                user.super_admin,
                current_user["member_id"],
                user.member_status,
                user.delete,
                user.member_id
                )

                return {
                    "message": "User access updated successfully",
                    "member_id": user.member_id,
                    "updated_by": current_user["member_id"]
                }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))







# ------------------------------------------------
#                Create Job Posting 
# ------------------------------------------------
# Create Job Posting 

@app.post("/create-posting")
async def create_user(posting: CreatePosting, current_user: dict = Depends(get_current_user)):
    pool = app.state.db_pool

    try:
        async with pool.acquire() as conn:
            # ------------------------------
            # Check if current_user is org_admin
            # ------------------------------
            admin_check = await conn.fetchrow(
                """
                SELECT recruiter_access
                FROM res_access
                WHERE member_id = $1 AND deleted = FALSE
                """,
                current_user["member_id"]
            )
            if not admin_check or not admin_check["recruiter_access"]:
                raise HTTPException(status_code=403, detail="Access denied: only member with recruiter acess can create job posts")


            # ------------------------------
            # creating posting
            # ------------------------------
            posting_id = str(uuid4())
            org_id = current_user["org_id"]

            org_id1 = org_id.replace("-", "_")
            # print(org_id1)
            print(posting.jd_id)



            await conn.execute(f"""insert into res_jd_{org_id1} (jd_filename, jd_status) values($1, $2)""", posting.filename, posting.status)



            await conn.execute(f"""
                INSERT INTO res_posting_{org_id1} (posting_id, postedby_id, postingstatus, job_title, orgname,  min_salary,  max_salary,  
                               salaryduration,  jd_id,  skill_weightage,  certification_weightage,  exp_weightage, qual_weightage,  
                               projects_weightage, applicant_count, deleted, crdatetime
                ) VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17
                )
            """,
            posting_id,
            current_user["member_id"], # access_by set to current logged-in org_admin
            posting.status,
            posting.title,
            posting.org_name,
            posting.min_salary,
            posting.max_salary,
            posting.salary_duration,
            posting.jd_id,
            posting.skillW,
            posting.certificationW,
            posting.expW,
            posting.qualW,
            posting.projectsW,
            posting.application_count, 
            posting.deleted, 
            datetime.utcnow()
            )

            return {
                "message": "Posting created successfully",
                "postedBy": current_user["member_id"],
                "postingName": posting.title
            }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))






# ------------------------------------------------
#             ❌ Delete Posting
# ------------------------------------------------



@app.put("/deletePosting")
async def deletePosting(posting: delete_Posting, current_user: dict = Depends(get_current_user)):
    pool = app.state.db_pool

    try:
        async with pool.acquire() as conn:
            # ------------------------------
            # Check if current_user is org_admin
            # ------------------------------
            admin_check = await conn.fetchrow(
                """
                SELECT recruiter_access
                FROM res_access
                WHERE member_id = $1 AND deleted = FALSE
                """,
                current_user["member_id"]
            )
            if not admin_check or not admin_check["recruiter_access"]:
                raise HTTPException(status_code=403, detail="Access denied: only recruiter can delete a job posting")

            # --------------------------------------
            # Check if the posting is still active
            # --------------------------------------
            org_id = current_user["org_id"]
            org_id1 = org_id.replace("-", "_")

            existing = await conn.fetchrow(
                f"""SELECT deleted,jd_id from res_posting_{org_id1} where posting_id = $1 """,
                posting.posting_id
            )

            # ------------------------------
            #       ❌ Delete Posting
            # ------------------------------
            
            if not existing["deleted"]:
                jd_id = existing["jd_id"]
                print(jd_id)
                await conn.execute(f"""Update res_posting_{org_id1} set deleted = true, deleted_by = $1 where posting_id = $2""",current_user["member_id"],posting.posting_id)

                await conn.execute(f"""Update res_jd_{org_id1} set jd_status = false where jd_id = $1 """,jd_id)

                return {
                    "message": "Job Posting deleted",
                    "posting_deleted_by": current_user["member_id"]
                }

            else:
                return {
                    "message": "Posting already deleted"
                }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))




# ------------------------------------------------
#                Add Organization
# ------------------------------------------------
# Create user endpoint

@app.post("/add-organization")
async def add_organization(orgDetails: addOrganization, current_user: dict = Depends(get_current_user)):
    pool = app.state.db_pool

    try:
        async with pool.acquire() as conn:
            # ------------------------------
            # Check if current_user is org_admin
            # ------------------------------
            admin_check = await conn.fetchrow(
                """
                SELECT super_admin
                FROM res_access
                WHERE member_id = $1 AND deleted = FALSE
                """,
                current_user["member_id"]
            )

            if not admin_check or not admin_check["super_admin"]:
                raise HTTPException(status_code=403, detail="Access denied: only super_admin can add organization")

            # ------------------------------
            # Check if new user already exists
            # ------------------------------
            existing = await conn.fetchrow(
                "SELECT member_email FROM res_access WHERE member_email = $1 AND deleted = FALSE",
                orgDetails.orgAdminEmail
            )
            if existing:
                raise HTTPException(status_code=400, detail="User already exists")

            # ------------------------------
            # Create new user password
            # ------------------------------
            member_id = str(uuid4())
            hashed_password = hash_password(orgDetails.member_password)


            result_id = await conn.fetchval(
                """
                INSERT INTO res_orgDetails (
                    org_name, org_industry, org_strength, org_revenue, lisence_count, lisence_type, orgaccess
                )
                VALUES ($1, $2, $3, $4, $5, $6, FALSE)
                RETURNING org_id
                """,
                orgDetails.orgName,
                orgDetails.org_industry,
                orgDetails.org_strength,
                orgDetails.org_revenue,
                orgDetails.lisence_count,
                orgDetails.lisence_type,
            )

            print("Inserted org ID:", str(result_id))


            await conn.execute("""
                INSERT INTO res_access (
                    member_id, org_id, member_email, member_firstname, member_lastname,
                    member_password, member_status, recruiter_access, org_admin, super_admin, access_by,
                    crdatetime, deleted
                ) VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, FALSE
                )
            """,
            member_id,
            str(result_id),
            orgDetails.orgAdminEmail,
            orgDetails.member_firstname,
            orgDetails.member_lastname,
            hashed_password,
            orgDetails.member_status,
            orgDetails.recruiter_access,
            orgDetails.orgadmin,
            orgDetails.super_admin,
            current_user["member_id"],  # access_by set to current logged-in org_admin
            datetime.utcnow()
            )

            return {
                "message": "Organization added successfully",
                "member_id": member_id,
                "email": orgDetails.orgAdminEmail,
                "created_by": current_user["member_id"]
            }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

