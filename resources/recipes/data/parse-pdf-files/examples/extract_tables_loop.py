import pdfplumber  # pip install pdfplumber

with pdfplumber.open("corpus/invoice-bordered-table.pdf") as pdf:
    for page in pdf.pages:
        for row in page.extract_tables()[0]:
            print(row)
