"""تشغيل Healup:   python run.py   ثم افتح  http://localhost:5000

للإنتاج (لينكس):  gunicorn "run:app"
"""
import os

from backend import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n  Healup يعمل الآن على: http://localhost:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("HEALUP_DEBUG") == "1")
