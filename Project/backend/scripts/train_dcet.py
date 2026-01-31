import sys
from backend.services.training_service import train_pdf

if len(sys.argv) < 5:
    print("Usage: python train_dcet.py <pdf> <subject_id> <unit_id> <doc_id>")
    sys.exit(1)

pdf = sys.argv[1]
subject = int(sys.argv[2])
unit = int(sys.argv[3])
doc = int(sys.argv[4])

count = train_pdf(pdf, subject, unit, doc)
print(f"✅ {count} chunks indexed successfully")
