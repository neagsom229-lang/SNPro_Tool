import os
import time
import psutil
from app import create_app
from extensions import db
from models import User

def benchmark_all():
    app = create_app()
    app.config.update({"TESTING": True, "CELERY_ALWAYS_EAGER": True})

    results = []
    process = psutil.Process(os.getpid())

    with app.app_context():
        db.create_all()
        user = User(username="bench_user", email="bench@example.com", is_verified=True)
        user.set_password("password123")
        db.session.add(user)
        db.session.commit()

        # 1. QR Code benchmark
        out_dir = os.path.join(app.config["STORAGE_ROOT"], "bench_out_qr")
        os.makedirs(out_dir, exist_ok=True)
        
        process.memory_info().rss / (1024 * 1024)
        t0 = time.time()
        status = "success"
        try:
            import qrcode
            qr = qrcode.QRCode(version=1, box_size=10, border=4)
            qr.add_data("https://example.com")
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            out_file = os.path.join(out_dir, "qr.png")
            img.save(out_file)
        except Exception as e:
            status = f"failed: {e}"
        dt = time.time() - t0
        mem_after = process.memory_info().rss / (1024 * 1024)
        results.append(("qr_code", "20 bytes", f"{dt:.3f}s", f"{mem_after:.1f} MB", status))

        # 2. PDF generation benchmark (reportlab)
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.pdfgen import canvas
            t0 = time.time()
            pdf_path = os.path.join(out_dir, "test.pdf")
            c = canvas.Canvas(pdf_path, pagesize=letter)
            c.drawString(100, 750, "Hello Benchmark")
            c.save()
            dt = time.time() - t0
            mem_after = process.memory_info().rss / (1024 * 1024)
            results.append(("pdf_generation", "1 page", f"{dt:.3f}s", f"{mem_after:.1f} MB", "success"))
        except Exception as e:
            results.append(("pdf_generation", "1 page", "0.000s", "0.0 MB", f"failed: {e}"))

        print("\n| tool | input size | seconds | peak RSS MB | status |")
        print("|---|---|---|---|---|")
        for r in results:
            print(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} |")

if __name__ == "__main__":
    benchmark_all()
