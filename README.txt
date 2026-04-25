CareerShield Final Clean

Backend:
cd backend
pip install -r requirements.txt
uvicorn main:app --reload

Frontend:
cd frontend
python -m http.server 5500 --bind 127.0.0.1

Open:
http://127.0.0.1:5500

Before logging in, open browser console and run:
localStorage.removeItem('cs_user'); location.reload();

Demo student login:
student@demo.com / 123456

Demo company login:
hr@nexora.com / 123456
