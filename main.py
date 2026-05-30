from fastapi import FastAPI, HTTPException
import psycopg2
from psycopg2.extras import RealDictCursor

app = FastAPI(
    title="스터디 매칭 게시판 API",
    description="데이터베이스 기말 과제를 위한 백엔드 API 문서입니다."
)

# 회원님의 정확한 데이터베이스 주소입니다.
DB_URL = "postgresql://postgres.xlpcvkiqsnkswbrawydf:Mitt%40l3262%40@aws-1-ap-northeast-2.pooler.supabase.com:6543/postgres"

def get_db_connection():
    try:
        conn = psycopg2.connect(DB_URL, cursor_factory=RealDictCursor)
        return conn
    except Exception as e:
        print("데이터베이스 연결 실패:", e)
        raise HTTPException(status_code=500, detail="데이터베이스 연결에 실패했습니다.")

@app.get("/", summary="서버 상태 확인")
def read_root():
    return {"message": "스터디 게시판 API 서버가 정상적으로 실행 중입니다!"}

# 1. 사용자 목록 조회 
@app.get("/users", summary="전체 사용자 목록 조회")
def get_users():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users;")
    users = cursor.fetchall()
    cursor.close()
    conn.close()
    return {"users": users}

# 2. 스터디 목록 조회
@app.get("/studies", summary="전체 스터디 모집글 조회")
def get_studies():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM study_posts;")
    studies = cursor.fetchall()
    cursor.close()
    conn.close()
    return {"studies": studies}

# 3. 스터디 참여하기 (★ 트랜잭션 핵심 포인트 ★)
@app.post("/studies/{post_id}/join/{user_id}", summary="스터디 참여하기 (트랜잭션)")
def join_study(post_id: int, user_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 트랜잭션 시작
        cursor.execute("SELECT current_capacity, target_capacity FROM study_posts WHERE post_id = %s FOR UPDATE;", (post_id,))
        post = cursor.fetchone()
        
        if not post:
            raise ValueError("스터디를 찾을 수 없습니다.")
        if post['current_capacity'] >= post['target_capacity']:
            raise ValueError("이미 모집이 마감된 스터디입니다.")

        # 중복 참여 방지 확인 (이미 참여한 사용자인지)
        cursor.execute("SELECT 1 FROM study_members WHERE post_id = %s AND user_id = %s;", (post_id, user_id))
        if cursor.fetchone():
            raise ValueError("이미 이 스터디에 참여한 사용자입니다.")

        # 참여자 명단에 추가 (INSERT)
        cursor.execute(
            "INSERT INTO study_members (post_id, user_id) VALUES (%s, %s);",
            (post_id, user_id)
        )
        
        # 스터디 모집글의 현재 인원 1 증가 (UPDATE)
        cursor.execute(
            "UPDATE study_posts SET current_capacity = current_capacity + 1 WHERE post_id = %s;",
            (post_id,)
        )
        
        conn.commit()
        return {"message": "스터디 참여가 완료되었습니다!", "success": True}
        
    except ValueError as ve:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail="서버 내부 오류가 발생하여 트랜잭션이 취소되었습니다.")
    finally:
        cursor.close()
        conn.close()