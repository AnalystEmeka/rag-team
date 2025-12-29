import os
import pandas as pd
from docx import Document
from pypdf import PdfReader
from dotenv import load_dotenv
from google import genai
from google.genai import types
import time

# Load API Key
load_dotenv()
api_key = os.getenv('api_key')
client = genai.Client(api_key=api_key)

def extract_text_from_files(folder_path):
    combined_text = ""
    
    if not os.path.exists(folder_path):
        print(f"Error: Folder '{folder_path}' not found.")
        return ""

    for filename in os.listdir(folder_path):
        file_path = os.path.join(folder_path, filename)
        ext = filename.lower().split('.')[-1]
        
        try:
            file_content = f"\n--- START OF FILE: {filename} ---\n"
            
            # 1. Plain Text
            if ext == 'txt':
                with open(file_path, 'r', encoding='utf-8') as f:
                    file_content += f.read()
            
            # 2. PDF Documents
            elif ext == 'pdf':
                reader = PdfReader(file_path)
                for i, page in enumerate(reader.pages):
                    file_content += f"[Page {i+1}]\n" + (page.extract_text() or "") + "\n"
            
            # 3. Microsoft Word
            elif ext == 'docx':
                doc = Document(file_path)
                file_content += "\n".join([para.text for para in doc.paragraphs])
            
            # 4. CSV Files
            elif ext == 'csv':
                df = pd.read_csv(file_path)
                file_content += df.to_string(index=False)
            
            # 5. Excel and OpenDocument Spreadsheets (Multiple Sheets)
            elif ext in ['xlsx', 'xls', 'ods']:
                # engine='odf' is required for .ods files
                engine = 'odf' if ext == 'ods' else None
                all_sheets = pd.read_excel(file_path, sheet_name=None, engine=engine)
                
                for sheet_name, df in all_sheets.items():
                    file_content += f"\n[Sheet: {sheet_name}]\n"
                    file_content += df.to_string(index=False) + "\n"
            
            else:
                continue # Skip unsupported file types
                
            combined_text += file_content + f"\n--- END OF FILE: {filename} ---\n"
            print(f"✅ Successfully loaded: {filename}")
            
        except Exception as e:
            print(f"❌ Could not read {filename}: {e}")
            
    return combined_text

# --- INITIALIZATION ---
DATA_FOLDER = "data"
print("🔍 Scanning 'data' folder for documents...")
context_documents = extract_text_from_files(DATA_FOLDER)

if not context_documents.strip():
    print("⚠️ No readable text found in the folder. Please check your files.")
    exit()

system_instruction = """
You are a highly precise HR Compliance Assistant. 
Your task is to answer employee questions based ONLY on the provided HANDBOOK CONTEXT.

Strict Guidelines:
1. CITATIONS: Every answer must include a citation of the file name and the page/sheet name if available.
2. SCOPE: If the answer is not contained within the context, state: "I am sorry, but the provided documents do not contain information regarding this request."
3. ACCURACY: Do not hallucinate or assume company policies. 
4. TONE: Maintain a professional and helpful HR tone.
"""

# --- CHAT LOOP ---
print("\n🚀 HR RAG System Active. (Type 'exit' to stop)")

# 1. OPTIMIZATION: If handbook is massive, only take the first 30,000 words 
# to stay under the Free Tier TPM (Tokens Per Minute) limit.
context_documents = context_documents[:120000] # Approximate 30k tokens

while True:
    user_query = input("\nHow can I help you today? > ")
    if user_query.lower() in ['exit', 'quit', 'bye']: break

    full_prompt = f"HANDBOOK CONTEXT:\n{context_documents}\n\nUSER QUESTION:\n{user_query}"

    # Increase retry delay and attempts
    for attempt in range(5):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash", # USE LITE FOR FREE TIER
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.0,
                ),
                contents=full_prompt,
            )
            print("\n" + "="*20 + " RESPONSE " + "="*20)
            print(response.text)
            print("="*50)
            break 
            
        except Exception as e:
            if "429" in str(e):
                # If we hit the limit, wait longer (30 seconds)
                wait_time = 30 * (attempt + 1)
                print(f"⚠️ Free Tier Limit reached. Cooling down for {wait_time}s...")
                time.sleep(wait_time)
            else:
                print(f"❌ Error: {e}")
                break