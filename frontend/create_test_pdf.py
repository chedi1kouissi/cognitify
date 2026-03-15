from reportlab.pdfgen import canvas

def create_sample_pdf():
    c = canvas.Canvas("sample_doc.pdf")
    c.drawString(100, 750, "The History of Artificial Intelligence")
    c.drawString(100, 730, "Artificial intelligence (AI) began in the 1950s with the Dartmouth conference.")
    c.drawString(100, 710, "Early researchers like Alan Turing and John McCarthy laid the foundations.")
    c.drawString(100, 690, "In recent years, large language models (LLMs) like Transformers revolutionized NLP.")
    c.drawString(100, 670, "Modern AI systems are trained on massive datasets using GPUs.")
    c.save()

if __name__ == "__main__":
    create_sample_pdf()
