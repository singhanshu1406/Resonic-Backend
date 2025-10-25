import os
from docx import Document        # For .docx files
import textract                  # For .doc files (older MS Word)
from PyPDF2 import PdfReader     # For PDF files
from openai import OpenAI
import os
from dotenv import load_dotenv

load_dotenv()

# Database config
API_KEY = os.getenv("OPENAI_API_KEY", "API Key")


# Initialize the client with your API key
client = OpenAI(api_key=API_KEY)


def read_file(file_path):
    """
    Reads and extracts text from .docx, .doc, or .pdf files.
    """

    if not os.path.exists(file_path):
        return "Error: File does not exist."

    # Get file extension
    ext = os.path.splitext(file_path)[1].lower()

    try:
        # For DOCX
        if ext == ".docx":
            doc = Document(file_path)
            text = "\n".join([para.text for para in doc.paragraphs])
            return text.strip()

        # For DOC (older Word format)
        elif ext == ".doc":
            text = textract.process(file_path)
            return text.decode("utf-8").strip()

        # For PDF
        elif ext == ".pdf":
            reader = PdfReader(file_path)
            text = ""
            for page in reader.pages:
                text += page.extract_text() or ""
            return text.strip()

        else:
            return "Unsupported file format. Please provide a .docx, .doc, or .pdf file."

    except Exception as e:
        return f"Error reading file: {e}"


# Example: Send a message to the GPT model
def ask_gpt(prompt, edu, exp, skills, cert, projects):
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # You can use gpt-4o, gpt-4-turbo, or gpt-3.5-turbo
            messages=[
                {"role": "system", "content": f"""I am providing you content of a JD and a resume. Can you extract these five things from the JD and teh Resume:
                  1. Educational Qualification, 2. Experience, 3. Skills, 4. Certifications, 5. Projects
                 Along with this i want to calculate the compatability of the resume with respect to the JD.
                 i am providing the weightage of these five parameters to calculate the  compatability.
                 Education qualification: {str(edu)}, Experience: {str(exp)}, skills: {str(skills)}, certification: {str(cert)}, Projects: {str(projects)}.
                 Kindly provide the compatability along with all the calculation."""},
                {"role": "user", "content": prompt}
            ]
        )

        return response.choices[0].message.content

    except Exception as e:
        return f"Error: {e}"



# Main 
if __name__ == "__main__":

    # JD_file_path = "Operations Coordinator JD.pdf".strip()
    # JD_file_path = "Backend Developer.pdf".strip()
    JD_file_path = "Generative AI Developer.pdf".strip()
    JDcontent = read_file(JD_file_path)
    resume_file_path = "Anshu resume SDE.pdf".strip()
    resumeContent = read_file(resume_file_path)
    # print("\n--- File Content ---\n")
    # print(content)
    content = "Job desctiption is as follows: " + JDcontent + ". Resume: " + resumeContent
    answer = ask_gpt(content, 20,20, 20, 20, 20)
    print("\n--- GPT Response ---\n")
    print(answer)


