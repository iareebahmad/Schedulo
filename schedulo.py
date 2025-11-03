import os
import datetime
import traceback
import streamlit as st
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.auth.transport.requests import Request

SCOPES = ['https://www.googleapis.com/auth/calendar']
TIMEZONE = 'Asia/Kolkata'
CREDENTIALS_FILE = 'credentials.json'
TOKEN_FILE = 'token.json'

st.set_page_config(page_title="Schedulo", page_icon="📅", layout="wide")

st.markdown("""
    <style>
    .title {
        font-size: 42px; 
        font-weight: bold; 
        color: #2CC985;
        text-align: center;
    }
    .subtitle {
        font-size: 16px;
        color: gray;
        text-align: center;
    }
    .section {
        background-color: #1E1E1E;
        padding: 25px;
        border-radius: 14px;
        margin-bottom: 25px;
    }
    .success {color: #2CC985; font-weight: bold;}
    .error {color: #FF6B6B; font-weight: bold;}
    </style>
""", unsafe_allow_html=True)

def authenticate_google():
    creds = None
    if os.path.exists(TOKEN_FILE):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        except Exception:
            creds = None

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                creds = None
        if not creds:
            if not os.path.exists(CREDENTIALS_FILE):
                st.error(f"Missing {CREDENTIALS_FILE}. Please upload your OAuth credentials.")
                return None
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
            with open(TOKEN_FILE, 'w') as token:
                token.write(creds.to_json())

    return build('calendar', 'v3', credentials=creds)


def parse_dt(date_str, time_str):
    return datetime.datetime.fromisoformat(f"{date_str}T{time_str}").isoformat()


def attendee_list_to_str(attendees):
    if not attendees:
        return ''
    return ', '.join([a.get('email') for a in attendees if a.get('email')])


def create_event(service, summary, start_dt_iso, end_dt_iso, attendees_emails, description=''):
    attendees = [{'email': e.strip()} for e in attendees_emails.split(',') if e.strip()]
    event = {
        'summary': summary,
        'description': description,
        'start': {'dateTime': start_dt_iso, 'timeZone': TIMEZONE},
        'end': {'dateTime': end_dt_iso, 'timeZone': TIMEZONE},
        'attendees': attendees,
    }
    return service.events().insert(calendarId='primary', body=event, sendUpdates='all').execute()


def list_upcoming(service, max_results=50):
    now = datetime.datetime.utcnow().isoformat() + 'Z'
    events_result = service.events().list(calendarId='primary', timeMin=now,
                                          maxResults=max_results, singleEvents=True,
                                          orderBy='startTime').execute()
    return events_result.get('items', [])


if 'authenticated' not in st.session_state:
    st.session_state.authenticated = False
if 'service' not in st.session_state:
    st.session_state.service = None


def login_screen():
    st.markdown("<div class='title'>Schedulo</div>", unsafe_allow_html=True)
    st.markdown("<div class='subtitle'>Modern Google Calendar Client by Areeb</div>", unsafe_allow_html=True)
    st.write("")

    st.markdown("### 🔐 Authenticate with Google Calendar")
    st.info("To use Schedulo, please sign in with your Google account and allow access to your calendar.")

    if st.button("Sign in with Google", use_container_width=True):
        with st.spinner("Opening authentication window..."):
            try:
                service = authenticate_google()
                if service:
                    st.session_state.authenticated = True
                    st.session_state.service = service
                    st.success("✅ Authentication successful!")
                    st.rerun()
            except Exception as e:
                st.error(f"Authentication failed: {e}")
                traceback.print_exc()


def main_ui():
    st.markdown("<div class='title'>Schedulo</div>", unsafe_allow_html=True)
    st.markdown("<div class='subtitle'>Modern Google Calendar Client by Areeb</div>", unsafe_allow_html=True)
    st.write("")

    service = st.session_state.service
    st.sidebar.header("Settings")
    max_results = st.sidebar.slider("Max Events to Show", 5, 100, 20)
    if st.sidebar.button("🔒 Logout"):
        st.session_state.authenticated = False
        st.session_state.service = None
        if os.path.exists(TOKEN_FILE):
            os.remove(TOKEN_FILE)
        st.success("Logged out successfully.")
        st.rerun()

    tab1, tab2 = st.tabs(["📅 Create Event", "📋 Upcoming Events"])

    with tab1:
        st.markdown("<div class='section'>", unsafe_allow_html=True)
        st.subheader("Create a new event")

        with st.form("create_event_form"):
            title = st.text_input("Event Title", placeholder="Team Sync Meeting")
            date_str = st.date_input("Date")
            start_time = st.time_input("Start Time", datetime.time(9, 0))
            end_time = st.time_input("End Time", datetime.time(10, 0))
            attendees = st.text_area("Attendees (comma-separated emails)", placeholder="email1@example.com, email2@example.com")
            description = st.text_area("Description", placeholder="Meeting notes...")
            submitted = st.form_submit_button("Create Event")

            if submitted:
                try:
                    start_iso = parse_dt(str(date_str), str(start_time)[:5])
                    end_iso = parse_dt(str(date_str), str(end_time)[:5])
                    created = create_event(service, title, start_iso, end_iso, attendees, description)
                    st.success(f"✅ Event created successfully!")
                    st.markdown(f"[Open in Google Calendar]({created.get('htmlLink')})")
                except Exception as e:
                    st.error(f"Failed to create event: {e}")
        st.markdown("</div>", unsafe_allow_html=True)

    with tab2:
        st.markdown("<div class='section'>", unsafe_allow_html=True)
        st.subheader("Upcoming Events")
        try:
            events = list_upcoming(service, max_results)
            if not events:
                st.success("🎉 No upcoming events found. Enjoy your free time!")
            else:
                for i, ev in enumerate(events, 1):
                    start = ev.get('start', {}).get('dateTime', ev.get('start', {}).get('date'))
                    title = ev.get('summary', '(No title)')
                    attendees = attendee_list_to_str(ev.get('attendees', []))
                    desc = ev.get('description', '')

                    with st.expander(f"📌 {title}"):
                        st.write(f"**Start:** {start}")
                        if attendees:
                            st.write(f"**Attendees:** {attendees}")
                        if desc:
                            st.write(f"**Description:** {desc}")
                        st.markdown(f"[Open in Google Calendar]({ev.get('htmlLink')})")
        except Exception as e:
            st.error(f"Error loading events: {e}")
        st.markdown("</div>", unsafe_allow_html=True)

if not st.session_state.authenticated:
    login_screen()
else:
    main_ui()
