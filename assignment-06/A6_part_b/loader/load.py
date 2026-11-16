import pandas as pd
import psycopg2
from sqlalchemy import create_engine, text
import sys, os

DB_NAME = os.environ["POSTGRES_DB"]           # change to YOUR PostgreSQL database name
DB_USER = os.environ["POSTGRES_USER"]       # change to YOUR PostgreSQL username
DB_PASSWORD = os.environ["POSTGRES_PASSWORD"]   # change to YOUR PostgreSQL password
DB_HOST = "db"
DB_PORT = "5432"

CSV_FILE = "/data/Cleaned_data.csv"   # your Assignment 3 output, in the same folder as this notebook

DB_PARAMS = {"dbname": DB_NAME, "user": DB_USER, "password": DB_PASSWORD,
             "host": DB_HOST, "port": DB_PORT}
engine = create_engine(f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}")
rejectdf = pd.DataFrame()

#############
# FUNCTIONS #
#############

def clean(value):
    # Turn pandas blanks into None (SQL NULL) and numpy numbers into plain Python numbers.
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value

def load_employees(good):
  global rejectdf
  df = good.copy()  # don't modify the original dataframe

  conn = psycopg2.connect(**DB_PARAMS)
  cursor = conn.cursor()


  ###############
  # DEPARTMENTS #
  ###############

  depts = df.drop_duplicates(subset=['Department'])

  for index, row in depts.iterrows():
    # No duplicates because departmentname is UNIQUE in the DB
    departmentname = clean(row['Department'])
    departmentdescription = clean(row['DepartmentDescription'])
    cursor.execute("""
        INSERT INTO departments (departmentname, departmentdescription)
        VALUES (%s, %s)
        ON CONFLICT DO NOTHING
        RETURNING departmentid
    """, (departmentname, departmentdescription))


  #############
  # JOBTITLES #
  #############
  
  titles = df.drop_duplicates(subset=['JobTitle'])

  for index, row in titles.iterrows():
    # No duplicates because jobtitle is UNIQUE in the DB
    jobtitle = clean(row['JobTitle'])
    cursor.execute("""
        INSERT INTO jobtitles (jobtitle)
        VALUES (%s)
        ON CONFLICT DO NOTHING
        RETURNING jobtitleid
    """, (jobtitle,))

  #############
  # DIVISIONS #
  #############

  divs = df.drop_duplicates(subset=['Division'])

  for index, row in divs.iterrows():
        # No duplicates because division is UNIQUE in the DB
        div = clean(row['Division'])
        cursor.execute("""
            INSERT INTO divisions (divtype)
            VALUES (%s)
            ON CONFLICT DO NOTHING
            RETURNING divisionid
        """, (div,))

  ###################
  # JOBDESCRIPTIONS #
  ###################

  descs = df.drop_duplicates(subset=['JobDescription'])
      
  for index, row in descs.iterrows():
    # No duplicates because description is UNIQUE in the DB
    description = clean(row['JobDescription'])

    # Get the foreign keys
    cursor.execute("""
        SELECT divisionid
        FROM divisions
        WHERE divtype = %s
    """, (clean(row['Division']),))
    divisionid = cursor.fetchone()[0]

    cursor.execute("""
        SELECT jobtitleid
        FROM jobtitles
        WHERE jobtitle = %s
    """, (clean(row['JobTitle']),))
    jobtitleid = cursor.fetchone()[0]

    cursor.execute("""
        INSERT INTO jobdescriptions (jobtitleid, divisionid, description)
        VALUES (%s, %s, %s)
        ON CONFLICT DO NOTHING
        RETURNING jobdescid
    """, (jobtitleid, divisionid, description))


    ######################
    # DIVISION LOCATIONS #
    ######################

    # Use div dict already organized for this
    # Waited to do this because of foreign key restraints

    for index, row in divs.iterrows():
      # No duplicates because divisionid is UNIQUE in the DB

      divstreet = clean(row['DivStreetAddress'])
      divcity   = clean(row['DivCity'])
      divstate  = clean(row['DivState'])
      divzip    = clean(row['DivZip'])
      divphone  = clean(row['DivisionPhone'])

      # Get the foreign key
      cursor.execute("""
          SELECT divisionid
          FROM divisions
          WHERE divtype = %s
      """, (clean(row['Division']),))
      divisionid = cursor.fetchone()[0]
      
      cursor.execute("""
          INSERT INTO divisionlocations (divisionid, divstreet, divcity, divstate, divzip, divisionphone)
          VALUES (%s, %s, %s, %s, %s, %s)
          ON CONFLICT DO NOTHING
          RETURNING divisionid
      """, (divisionid, divstreet, divcity, divstate, divzip, divphone))

  for index, row in good.iterrows():
        
        ###################
        # PERSONALDETIALS #
        ###################

        ssn           = clean(row['SocialSecurity'])
        name          = clean(row['Name'])
        honorific     = clean(row['Honorific'])
        highestdegree = clean(row['HighestDegree'])
        email         = clean(row['Email'])
        phonenumber   = clean(row['PhoneNumber'])
        birthdate     = clean(row['Birthdate'])
        perstreet     = clean(row['PerStreetAddress'])
        percity       = clean(row['PerCity'])
        perstate      = clean(row['PerState'])
        perzip        = clean(row['PerZip'])

        ###################
        # EMPLOYEEDETAILS #
        ###################

        salary = clean(row['Salary'])
        employeeid = clean(row['EmployeeID'])

        # Acquire foreign keys

        cursor.execute("""
            SELECT departmentid
            FROM departments
            WHERE departmentname = %s
        """, (clean(row['Department']),))
        departmentid = cursor.fetchone()[0]

        cursor.execute("""
            SELECT divisionid
            FROM divisions
            WHERE divtype = %s
        """, (clean(row['Division']),))
        divisionid = cursor.fetchone()[0]
    
        cursor.execute("""
            SELECT jobtitleid
            FROM jobtitles
            WHERE jobtitle = %s
        """, (clean(row['JobTitle']),))
        jobtitleid = cursor.fetchone()[0]

        try:
          perzip = int(perzip)
        except TypeError:
          pass

        cursor.execute("SAVEPOINT insert_personal")

        try:
          cursor.execute("""INSERT INTO personaldetails (
              ssn,
              name,
              honorific,
              highestdegree,
              email,
              phonenumber,
              birthdate,
              perstreet,
              percity,
              perstate,
              perzip)
              VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
              ON CONFLICT (ssn) DO NOTHING
          """, (ssn, name, honorific, highestdegree, email, phonenumber, birthdate, perstreet, percity, perstate, perzip))

          cursor.execute("""INSERT INTO employeedetails (employeeid, ssn, departmentid, jobtitleid, divisionid, salary)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT DO NOTHING
            RETURNING (emp_id)
          """, (employeeid, ssn, departmentid, jobtitleid, divisionid, salary))

          conn.commit()
          
        except Exception as e:
          # print(e)
          cursor.execute('ROLLBACK TO SAVEPOINT insert_personal')
          rejectdf = pd.concat([rejectdf, row.to_frame().T], ignore_index=True)

  conn.commit()
  cursor.close()
  conn.close()

def main():
    df = pd.read_csv(CSV_FILE)
    FILTER_FROM_WHERE = """
      FROM employeedetails e
      JOIN personaldetails p ON e.ssn = p.ssn
      JOIN departments d ON e.departmentid = d.departmentid
      JOIN divisions v ON e.divisionid = v.divisionid
      JOIN jobtitles jt ON e.jobtitleid = jt.jobtitleid
    """

    headcount_query = """SELECT COUNT(*) AS headcount""" + FILTER_FROM_WHERE + ";"

    with engine.connect() as conn:
      before = "Headcount Before " + str(conn.execute(text(headcount_query)).scalar())

    # Drop initial column
    del df[df.columns[0]]
    rejectdf = pd.DataFrame(columns=df.columns)

    print(f'Dataframe shape: {df.shape}\n')
    df.isna().sum()

    df['Birthdate'] = pd.to_datetime(df['Birthdate'], errors='coerce').dt.date
    print(f"Number of missing birthdates: {df['Birthdate'].isna().sum()}")

    df['Salary'] = pd.to_numeric(df['Salary'], errors='coerce')
    print(f"Number of missing salaries: {df['Salary'].isna().sum()}")

    df['EmployeeID'] = pd.to_numeric(df['EmployeeID'], errors='coerce')
    print(f"Number of missing employee IDs: {df['EmployeeID'].isna().sum()}")

    EMPLOYEE_TABLES = [
        "departments",
        "jobtitles",
        "divisions",
        "jobdescriptions",
        "divisionlocations",
        "personaldetails",
        "employeedetails"
    ]

    def table_counts(tables):
        with engine.connect() as conn:
            return {
                t: conn.execute(
                    text(f"SELECT COUNT(*) FROM {t};")
                ).scalar()
                for t in tables
            }
        

    # First run
    load_employees(df)
    after_run_1 = table_counts(EMPLOYEE_TABLES)

    # Expected counts from CSV
    expected = {
        "departments": df["Department"].nunique(),
        "jobtitles": df["JobTitle"].nunique(),
        "divisions": df["Division"].nunique(),
        "jobdescriptions": df["JobDescription"].nunique(),
        "divisionlocations": df["Division"].nunique(),
        "personaldetails": df["SocialSecurity"].nunique(),
        "employeedetails": df["EmployeeID"].nunique()
    }

    with engine.connect() as conn:
      after =  "Headcount After " + str(conn.execute(text(headcount_query)).scalar())
      
    print(before)
    print(after)

    rejectdf.shape


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"LOAD FAILED: {exc}")
        sys.exit(1)

  