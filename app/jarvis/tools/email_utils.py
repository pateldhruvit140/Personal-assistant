\
import os
import base64
import sys
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from typing import Optional # Added Optional
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# If modifying these SCOPES, delete the file token.json.
SCOPES = ['https://www.googleapis.com/auth/gmail.send']
# Path to the credentials file downloaded from Google Cloud Console
# Assumes this script is in adk-voice-agent/app/jarvis/tools/
# and credentials.json is in adk-voice-agent/
CREDENTIALS_FILE = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'credentials.json')
TOKEN_FILE = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'gmail_token.json')

def get_gmail_service():
    """Shows basic usage of the Gmail API.
    Lists the user's Gmail labels.
    """
    creds = None
    # The file gmail_token.json stores the user's access and refresh tokens, and is
    # created automatically when the authorization flow completes for the first
    # time.
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as e:
                print(f"Failed to refresh token: {e}")
                creds = None # Force re-authentication
        if not creds: # If refresh failed or no token at all
            if not os.path.exists(CREDENTIALS_FILE):
                print(f"Error: Credentials file not found at {os.path.abspath(CREDENTIALS_FILE)}")
                print("Please download your OAuth 2.0 credentials from Google Cloud Console and place it as 'credentials.json' in the project root.")
                return None
            flow = InstalledAppFlow.from_client_secrets_file(
                CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        # Save the credentials for the next run
        with open(TOKEN_FILE, 'w') as token:
            token.write(creds.to_json())

    try:
        service = build('gmail', 'v1', credentials=creds)
        return service
    except HttpError as error:
        print(f'An API error occurred: {error}')
        return None
    except Exception as e:
        print(f'An unexpected error occurred while building the service: {e}')
        return None

def create_message(sender, to, subject, message_text, attachment_path=None):
    """Create a message for an email.

    Args:
        sender: Email address of the sender.
        to: Email address of the receiver.
        subject: The subject of the email message.
        message_text: The text (HTML or plain) of the email message.
        attachment_path: Path to the file to attach (optional).

    Returns:
        An object containing a base64url encoded email object.
    """
    if attachment_path and os.path.exists(attachment_path):
        message = MIMEMultipart()
        message['to'] = to
        message['from'] = sender
        message['subject'] = subject

        # Ensure message_text is treated as HTML
        msg_body = MIMEText(message_text, 'html')
        message.attach(msg_body)

        with open(attachment_path, "rb") as f:
            part = MIMEApplication(
                f.read(),
                Name=os.path.basename(attachment_path)
            )
        # After the file is read, the MIMEApplication part needs to be configured.
        part['Content-Disposition'] = f'attachment; filename="{os.path.basename(attachment_path)}"'
        message.attach(part)
        
        encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        return {'raw': encoded_message}
    else:
        # Ensure message_text is treated as HTML
        message = MIMEText(message_text, 'html')
        message['to'] = to
        message['from'] = sender
        message['subject'] = subject
        encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        return {'raw': encoded_message}

def send_gmail_message(service, user_id, message):
    """Send an email message.

    Args:
        service: Authorized Gmail API service instance.
        user_id: User's email address. The special value "me"
        can be used to indicate the authenticated user.
        message: Message to be sent.

    Returns:
        Sent Message.
    """
    try:
        sent_message = service.users().messages().send(userId=user_id, body=message).execute()
        print(f"Message Id: {sent_message['id']}")
        return sent_message
    except HttpError as error:
        print(f'An API error occurred: {error}')
        return None
    except Exception as e:
        print(f'An unexpected error occurred while sending the message: {e}')
        return None

def send_email(to: str, subject: str, body: str, attachment_filename: Optional[str] = None) -> str:
    """
    Sends an email using the Gmail API.

    Args:
        to: The recipient's email address.
        subject: The subject of the email.
        body: The body content of the email.
        attachment_filename: Filename of the attachment to include (optional).
                             Assumes the file is in the same directory as this script.

    Returns:
        A string indicating success or failure.
    """
    service = get_gmail_service()
    if not service:
        return "Failed to get Gmail service. Make sure you have run the setup."

    sender_email = "me"
    full_attachment_path = None

    if attachment_filename:
        script_dir = os.path.dirname(__file__)
        full_attachment_path = os.path.join(script_dir, attachment_filename)
        if not os.path.exists(full_attachment_path):
            print(f"Attachment file not found: {full_attachment_path}")
            return f"Attachment file '{attachment_filename}' not found in the tools directory."

    message = create_message(sender_email, to, subject, body, full_attachment_path)
    if not message:
        return "Failed to create email message."

    sent_message = send_gmail_message(service, "me", message)
    if sent_message:
        return f"Email sent successfully! Message ID: {sent_message['id']}"
    else:
        return "Failed to send email."

def setup_credentials():
    """
    Guides the user through the OAuth 2.0 authorization process for Gmail API
    and saves the token.
    """
    print("Starting Gmail API credential setup...")
    creds = None
    # Check if token file exists
    if os.path.exists(TOKEN_FILE):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        except Exception as e:
            print(f"Error loading token file: {e}. Will attempt to re-authorize.")
            creds = None
            
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("Refreshing expired credentials...")
            try:
                creds.refresh(Request())
            except Exception as e:
                print(f"Failed to refresh token: {e}. Please re-authorize.")
                # Delete potentially corrupt token file
                if os.path.exists(TOKEN_FILE):
                    os.remove(TOKEN_FILE)
                creds = None # Force re-authentication
        
        if not creds: # If refresh failed or no token at all
            print("No valid credentials found. Starting OAuth flow...")
            if not os.path.exists(CREDENTIALS_FILE):
                print(f"Error: Credentials file ('credentials.json') not found in the project root: {os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))}")
                print("Please download your OAuth 2.0 credentials from Google Cloud Console and place it as 'credentials.json' in the project root directory.")
                return False

            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            print("Please follow the instructions in your browser to authorize the application.")
            creds = flow.run_local_server(port=0) # Opens browser for auth
        
        # Save the credentials for the next run
        with open(TOKEN_FILE, 'w') as token_file_handle:
            token_file_handle.write(creds.to_json())
        print(f"Credentials saved to {os.path.abspath(TOKEN_FILE)}")
        return True
    else:
        print("Credentials are valid and up to date.")
        return True

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'setup':
        print(f"Looking for credentials.json at: {os.path.abspath(CREDENTIALS_FILE)}")
        print(f"Token will be saved to: {os.path.abspath(TOKEN_FILE)}")
        if setup_credentials():
            print("Setup successful. You can now use the send_email tool.")
            # Test sending an email (optional, consider user privacy)
            # print("Attempting to send a test email to yourself...")
            # service = get_gmail_service()
            # if service:
            #     profile = service.users().getProfile(userId='me').execute()
            #     test_email_address = profile['emailAddress']
            #     if test_email_address:
            #         result = send_email(test_email_address, "Gmail API Setup Test", "This is a test email from your new Gmail utility.")
            #         print(result)
            #     else:
            #         print("Could not retrieve your email address to send a test email.")
            # else:
            #     print("Could not get Gmail service to send a test email.")
        else:
            print("Setup failed. Please check the error messages and try again.")
    elif len(sys.argv) > 4 and sys.argv[1] == 'send':
        # Example: python email_utils.py send "recipient@example.com" "Test Subject" "Test body content"
        to_email = sys.argv[2]
        subject = sys.argv[3]
        body = sys.argv[4]
        attachment = sys.argv[5] if len(sys.argv) > 5 else None
        print(f"Sending email to: {to_email}")
        result = send_email(to_email, subject, body, attachment)
        print(result)
    else:
        print("Usage:")
        print(f"  python {os.path.basename(__file__)} setup          - To authorize and save credentials.")
        print(f"  python {os.path.basename(__file__)} send <to> <subject> <body> [attachment] - To send an email.")
        print("\\nEnsure 'credentials.json' is in the project root directory before running 'setup'.")
        print(f"Project root assumed to be: {os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))}")

