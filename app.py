import base64
import os

import requests
from flask import Flask, request, render_template

app = Flask(__name__)

# --- Security Improvement: Use an environment variable for the secret key ---
app.secret_key = os.getenv("FLASK_SECRET_KEY", "supersecret")

# --- Power Automate Flow Config ---
FLOW_URL = os.getenv("FLOW_URL", "https://default6c807b81b5ae49e1be684627b1f6da.ff.environment.api.powerplatform.com:443/powerautomate/automations/direct/workflows/6f003ec6fd9c4a1e8f47abe82fbe3ccc/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=q1TEnPgUqCKW3BmYDJ3LLsSk4_VPlSaFyemuDw69Onw")

# Allowed file extensions for uploads
ALLOWED_EXTENSIONS = {'pdf', 'jpg', 'jpeg', 'png', 'docx', 'txt', 'mp4', 'mov', 'avi'}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB limit

def allowed_file(filename):
    """Check if the file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def allowed_file_size(file):
    """Check if the file size is within limits"""
    file.seek(0, 2)  # Seek to end
    size = file.tell()
    file.seek(0)  # Reset to beginning
    return size <= MAX_FILE_SIZE


def encode_file(uploaded_file):
    """Convert a Werkzeug FileStorage into {name, contentBytes} dict."""
    if not uploaded_file or uploaded_file.filename == "":
        return {"name": "", "contentBytes": ""}
    content = uploaded_file.read()
    return {
        "name": uploaded_file.filename,
        "contentBytes": base64.b64encode(content).decode("utf-8")
    }


def send_to_flow(form_data, id_file, acad_file, vidsub_file, reflet_file):
    """Sends collected data + files to Power Automate Flow"""
    
    # Handle Age conversion safely
    try:
        age_value = int(form_data.get("age", 0)) if form_data.get("age") else 0
    except (ValueError, TypeError):
        age_value = 0
    
    # Map form fields to Power Automate schema
    # Using firstname/surname from new Legacy Academy form
    payload = {
        "Email": form_data.get("email", ""),
        "Name": form_data.get("firstname", ""),
        "Surname": form_data.get("surname", ""),
        "Age": age_value,
        "CellNo": form_data.get("cellno", ""),
        "DOB": form_data.get("dob", ""),
        "Gender": form_data.get("gender", ""),
        "GName": form_data.get("gname", ""),
        "GCellNo": form_data.get("gcellno", ""),
        "GEmail": form_data.get("gemail", ""),
        "RelToApplicant": form_data.get("reltoapplicant", ""),
        "SchoolType": form_data.get("schooltype", ""),
        "SchoolName": form_data.get("schoolname", ""),
        "EduBckrnd": form_data.get("schooltype", ""),
        "Institute": form_data.get("schoolname", ""),
        "Grade": form_data.get("grade", ""),
        "LeadershipRoles": form_data.get("leadershiproles", ""),
        "LeadershipQualities": form_data.get("leadershipqualities", ""),
        "CommunityWork": form_data.get("communitywork", ""),
        "VolunteerActivities": form_data.get("volunteeractivities", ""),
        "VolunteerSkills": form_data.get("volunteerskills", ""),
        "ComunityWrk": form_data.get("communitywork") == "Yes",
        "CmunityWrkDesc": form_data.get("volunteeractivities", ""),
        "Skills": form_data.get("volunteerskills", ""),
        "Area": form_data.get("area", ""),
        "AcademicRecord": encode_file(acad_file),
        "IDCopy": encode_file(id_file),
        "RefLet": encode_file(reflet_file),
        "Consent": form_data.get("consent") == "on",
        "Commitment": form_data.get("commitment") == "on",
        "PhotVidAprov": form_data.get("photvidaprov") == "on",
        "PrintName": form_data.get("printname", ""),
        "PrintEmail": form_data.get("printemail", ""),
        "PrintPhone": form_data.get("printphone", "")
    }

    headers = {"Content-Type": "application/json"}
    try:
        response = requests.post(FLOW_URL, headers=headers, json=payload, timeout=30)
        
        print(f"Response Status: {response.status_code}")
        print(f"Response Text: {response.text[:500]}")
        
        response.raise_for_status()
        return response.status_code, response.text
    except requests.exceptions.Timeout:
        return None, "Request timed out after 30 seconds"
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {str(e)}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Error response: {e.response.text}")
        return None, str(e)


@app.route("/", methods=["GET", "POST"])
def upload_file():
    message = None
    message_type = None
    form_data = {}
    
    if request.method == "POST":
        print("POST received")
        # Preserve form data
        form_data = request.form.to_dict()
        
        # Get files
        id_file = request.files.get("idcopy")
        acad_file = request.files.get("academicrecord")
        vidsub_file = request.files.get("vidsub")
        reflet_file = request.files.get("reflet")

        print(f"id_file: {id_file}, filename: {id_file.filename if id_file else None}")
        print(f"acad_file: {acad_file}, filename: {acad_file.filename if acad_file else None}")

        if not id_file:
            message = "ID Copy file is required"
            message_type = "error"
        elif not acad_file:
            message = "Academic Record file is required"
            message_type = "error"
        else:
            try:
                status, resp_text = send_to_flow(
                    request.form, id_file, acad_file, vidsub_file, reflet_file
                )
                if status:
                    message = (
                        "Successfully sent to NMCF Team\n"
                        f"You will recieve a confirmaion email shortly"
                    )
                    message_type = "success"
                    form_data = {}  # Clear form on success
                else:
                    message = f"Error: {resp_text}"
                    message_type = "error"
            except Exception as e:
                message = f"Error: {str(e)}"
                message_type = "error"

    return render_template("upload.html", message=message, message_type=message_type, form_data=form_data)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000, threaded=True)
