from dotenv import load_dotenv
import psycopg2
import os

load_dotenv()

# Database config
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "your_db_password")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "resonic")


def createTables(cursor,org_id):
    try: 
        org_id1 = org_id.replace("-", "_")
        print(org_id1)

        query_res_posting = f""" CREATE TABLE res_posting_{org_id1} (
        posting_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        postedBy_id UUID NOT NULL,
        postingStatus BOOLEAN DEFAULT FALSE,
        job_title VARCHAR(50),
        orgName VARCHAR(50),
        min_salary BIGINT,
        max_salary BIGINT,
        salaryDuration VARCHAR(50),
        jd_id BOOLEAN DEFAULT FALSE,
        skill_weightage INTEGER,
        certification_weightage INTEGER,
        exp_weightage INTEGER,
        qual_weightage INTEGER,
        projects_weightage INTEGER,
        crdatetime TIMESTAMPTZ DEFAULT NOW(),
        applicant_count INTEGER DEFAULT 0,
        deleted BOOLEAN DEFAULT FALSE,

        CONSTRAINT fk_postedBy
            FOREIGN KEY (postedBy_id)
            REFERENCES res_access(member_id)
            ON DELETE CASCADE
    );
    """
        
        query_res_applicants = f"""CREATE TABLE res_applicants_{org_id1} (
        applicant_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        posting_id UUID NOT NULL,
        resume_filename TEXT,
        skills VARCHAR(50),
        qualification VARCHAR(50),
        certification VARCHAR(50),
        project_domain BIGINT,
        min_score VARCHAR(50),
        crdatetime TIMESTAMPTZ DEFAULT NOW(),
        jd_status BOOLEAN DEFAULT FALSE,
        matching_profiles VARCHAR(200),

        CONSTRAINT fk_posting
            FOREIGN KEY (posting_id)
            REFERENCES res_posting_{org_id1}(posting_id)
            ON DELETE CASCADE
    );
    """


        query_res_jd = f"""CREATE TABLE res_jd_{org_id1} (
        jd_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        jd_filename TEXT,
        exp_req INTEGER,
        skills VARCHAR(50),
        qualification VARCHAR(50),
        certification VARCHAR(50),
        project_domain BIGINT,
        min_score VARCHAR(50),
        crdatetime TIMESTAMPTZ DEFAULT NOW(),
        jd_status BOOLEAN DEFAULT FALSE
    );
    """
        # print(query_res_posting)
        cursor.execute(query_res_posting)
        cursor.execute(query_res_jd)
        cursor.execute(query_res_applicants)
        return 1
    except:
        return 0

def connect():
    """ Connect to the PostgreSQL database server """
    
    # Connect to the School database
    conn = psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST
    )
    try:

        # connect to the PostgreSQL server
        print('Connecting to the PostgreSQL database...')
        
        # create a cursor
        cursor = conn.cursor()
        
    # execute a statement
        cursor.execute('SELECT org_id from res_orgDetails where orgaccess is false')

        # display the PostgreSQL database server version
        organisations = cursor.fetchall()
        for org_id in organisations:
            
            print("Creating tables for organization ID: "+str(org_id[0]))
            tablesCreated = createTables(cursor,str(org_id[0]))
            if tablesCreated == 1:
                UpdateQuery =f"""Update res_orgDetails set 
                 orgAccess = true where org_id = '{str(org_id[0])}' """    
                cursor.execute(UpdateQuery)
                
                


    # close the communication with the PostgreSQL

        cursor.close()
        conn.commit()
    except (Exception, psycopg2.DatabaseError) as error:
        print(error)
    finally:
        if conn is not None:
            conn.close()
            print('Database connection closed.')


if __name__ == '__main__':
    connect()