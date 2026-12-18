import io
from docx import Document as DocxDocument
from pypdf import PdfWriter

from conftest import register_and_login


def test_txt_and_docx_upload_and_validation(client):
    headers = register_and_login(client, "docs@example.com")

    # 1. Valid TXT upload
    txt_bytes = (
        b"Operating Systems: Software that manages computer hardware and software resources.\n"
        b"Virtual Memory: Memory management technique providing an idealized abstraction of storage.\n"
        b"Deadlock: A state where processes wait indefinitely for resources held by each other."
    )
    resp = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("os_notes.txt", txt_bytes, "text/plain")},
        data={"subject": "Operating Systems"},
    )
    assert resp.status_code == 201
    doc = resp.json()
    assert doc["processing_status"] == "processed"
    assert doc["word_count"] > 20

    # 2. Valid DOCX upload
    docx_buf = io.BytesIO()
    d = DocxDocument()
    d.add_paragraph("Database Normalization organizes tables to minimize data redundancy.")
    d.add_paragraph("First Normal Form (1NF) ensures atomic column values.")
    d.save(docx_buf)
    docx_buf.seek(0)

    docx_resp = client.post(
        "/api/documents/upload",
        headers=headers,
        files={
            "file": (
                "dbms.docx",
                docx_buf.read(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert docx_resp.status_code == 201
    assert docx_resp.json()["processing_status"] == "processed"
    assert "Normalization" in docx_resp.json()["extracted_text"]

    # 3. Empty file rejected
    empty_resp = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert empty_resp.status_code == 400

    # 4. Unsupported extension rejected
    bad_ext = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("image.png", b"fakepng", "image/png")},
    )
    assert bad_ext.status_code == 400

    # 5. Corrupted PDF rejected
    bad_pdf = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("broken.pdf", b"%PDF-1.4 corrupted garbage bytes", "application/pdf")},
    )
    assert bad_pdf.status_code == 400


def test_scanned_pdf_flags_ocr_required(client):
    headers = register_and_login(client, "ocr@example.com")

    # Create a valid PDF with a blank page (no selectable text -> simulates scanned PDF)
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    pdf_buf = io.BytesIO()
    writer.write(pdf_buf)
    pdf_buf.seek(0)

    resp = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("scanned.pdf", pdf_buf.read(), "application/pdf")},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["processing_status"] == "ocr_required"
    assert "OCR" in data["status_message"]

    # Attempting AI summary on OCR-required PDF must return 400
    sum_resp = client.post(
        "/api/summaries/generate",
        headers=headers,
        json={"document_id": data["id"], "summary_type": "short"},
    )
    assert sum_resp.status_code == 400
    assert "OCR" in sum_resp.json()["detail"]
