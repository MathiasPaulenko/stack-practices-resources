import pikepdf  # pip install pikepdf

with pikepdf.open("corpus/encrypted.pdf", password="corpus-pass") as pdf:
    pdf.save("unlocked.pdf")
