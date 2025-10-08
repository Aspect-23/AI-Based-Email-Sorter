import json
import os
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from litellm import completion

# Hardcoded credentials for testing
OPENROUTER_API_KEY = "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"
GMAIL_USER = "suheil.farhan2421@gmail.com"  # Your Gmail address

# Gmail API setup
SCOPES = ['https://www.googleapis.com/auth/gmail.modify']
creds = None
if os.path.exists('token.json'):
    creds = Credentials.from_authorized_user_file('token.json', SCOPES)
if not creds or not creds.valid:
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        flow = InstalledAppFlow.from_client_secrets_file('client_secret_325630573673-e9rjionuii5ijhkoovebu8tertl57697.apps.googleusercontent.com.json', SCOPES)
        creds = flow.run_local_server(port=0)
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
service = build('gmail', 'v1', credentials=creds)

# System prompt with strict JSON enforcement
system_prompt = """
You are an Email Sorting & Reply AI for QuickShop Deals. Analyze each email and:
1. Categorize it as: complaint, order, spam, or other.
2. Draft a short, professional reply based on the category:
   - Complaint: Acknowledge, offer assistance (e.g., refund/replacement).
   - Order: Provide order status or next steps.
   - Spam: Polite caution, no sensitive info (e.g., "We don’t request such details via email").
   - Other: Generic polite response.
Return ONLY a valid JSON object with NO additional text, following this exact format:
{
  "category": "complaint|order|spam|other",
  "reply": "Your drafted reply here"
}
Example:
{
  "category": "complaint",
  "reply": "We apologize for the issue. Please provide your order number for assistance."
}
Analyze for:
- Complaints: Issues with products/services (e.g., defective, late).
- Orders: Questions about order status, delivery, or purchases.
- Spam: Urgent language, suspicious links, or requests for sensitive info (e.g., credit card, passwords).
- Other: Anything else (e.g., general inquiries).
Keep replies concise and natural. Fix any email typos for clarity.
"""

def categorize_and_reply(email):
    """Process email with DeepSeek and return category + reply."""
    email_content = f"From: {email['from']}\nSubject: {email['subject']}\nBody: {email['body']}"
    response = completion(
        model="openrouter/deepseek/deepseek-chat",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": email_content}
        ],
        api_key=OPENROUTER_API_KEY,
        base_url="https://openrouter.ai/api/v1",
        temperature=0.7,
        max_tokens=200
    )
    raw_content = response.choices[0].message.content.strip()
    print(f"Raw API Response: {raw_content}")  # Debug raw output
    try:
        return json.loads(raw_content)
    except json.JSONDecodeError as e:
        print(f"JSON Decode Error for email {email['id']}: {e}. Raw content: {raw_content}")
        # Fallback: Return default response if JSON parsing fails
        return {"category": "other", "reply": "Thank you for your email. We’ll review it and respond soon."}

def create_gmail_draft(to, subject, body):
    """Create a draft email in Gmail."""
    from email.mime.text import MIMEText
    import base64
    message = MIMEText(body)
    message['to'] = to
    message['subject'] = f"Re: {subject}"
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    draft = service.users().drafts().create(userId='me', body={'message': {'raw': raw}}).execute()
    print(f"Draft created for {to}: {subject}")

def process_fake_emails():
    """Process fake emails from JSON file for demo."""
    with open('fake_emails.json', 'r') as f:
        emails = json.load(f)
    
    results = []
    for email in emails:
        result = categorize_and_reply(email)
        results.append({
            "email_id": email["id"],
            "from": email["from"],
            "subject": email["subject"],
            "category": result["category"],
            "reply": result["reply"]
        })
        print(f"Email ID: {email['id']}, Category: {result['category']}, Reply: {result['reply']}")
        
        # For demo, skip Gmail drafts; uncomment below for real Gmail
        # create_gmail_draft(email['from'], email['subject'], result['reply'])
    
    return results

def process_real_emails(max_results=5):
    """Process real Gmail emails (for production)."""
    results = service.users().messages().list(userId='me', maxResults=max_results).execute()
    messages = results.get('messages', [])
    
    for msg in messages:
        email = service.users().messages().get(userId='me', id=msg['id']).execute()
        headers = {h['name']: h['value'] for h in email['payload']['headers']}
        from_email = headers.get('From', '')
        subject = headers.get('Subject', '')
        body = email['snippet']  # Simplified; use payload for full body
        email_data = {"from": from_email, "subject": subject, "body": body}
        
        result = categorize_and_reply(email_data)
        create_gmail_draft(from_email, subject, result['reply'])
        print(f"Email from {from_email}, Category: {result['category']}, Reply: {result['reply']}")

if __name__ == "__main__":
    # Demo mode: Process fake emails
    print("Processing fake emails for demo...")
    process_fake_emails()
    
    # Uncomment for real Gmail processing (after testing)
    # print("Processing real Gmail emails...")
    # process_real_emails(max_results=5)