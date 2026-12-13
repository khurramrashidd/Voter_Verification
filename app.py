import os
from flask import Flask, render_template, request, redirect, url_for, flash, session
import datetime

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

# --- DUMMY DATABASE ---
users_db = [
    {"user_id": 101, "name": "Lal Kumar", "voter_id": "BHR1234567", "role": "voter", "has_voted": False, "identity_status": "verified"},
    {"user_id": 102, "name": "Sita Devi", "voter_id": "BHR2345678", "role": "voter", "has_voted": True, "identity_status": "verified"},
    {"user_id": 103, "name": "Ranjan Singh", "voter_id": "BHR3456789", "role": "voter", "has_voted": False, "identity_status": "aadhaar_missing"},
    {"user_id": 104, "name": "Priya Jha", "voter_id": "BHR4567890", "role": "voter", "has_voted": False, "identity_status": "voterid_missing"},
    {"user_id": 901, "name": "Officer Rajesh", "voter_id": "ADMIN001", "role": "officer", "has_voted": False, "identity_status": "verified"}
]
candidates_db = [
    {"candidate_id": 1, "name": "Surya Pratap Singh", "party": "Lok Vikas Party"},
    {"candidate_id": 2, "name": "Anjali Mehta", "party": "Jan Shakti Morcha"},
    {"candidate_id": 3, "name": "Vikram Rathore", "party": "Rashtriya Ekta Dal"},
]
votes_db = []
audit_log_db = []

# --- HELPER FUNCTIONS ---
def find_user_by_voter_id(voter_id):
    for user in users_db:
        if user.get("voter_id") == voter_id:
            return user
    return None

def log_admin_action(admin_id, voter_id, action, reason):
    log_entry = {
        "admin_id": admin_id, "voter_id": voter_id, "action_type": action,
        "reason": reason, "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    audit_log_db.append(log_entry)

# --- ROUTES ---
@app.route('/')
def index():
    return render_template('index.html')

## --- Voter Workflow ---
@app.route('/voter_login', methods=['GET', 'POST'])
def voter_login():
    if request.method == 'POST':
        voter_id = request.form['voter_id'].strip().upper()
        voter = find_user_by_voter_id(voter_id)

        if not voter:
            flash('Voter ID not found in the database.', 'danger')
            return redirect(url_for('voter_login'))

        if voter['has_voted']:
            flash('This Voter ID has already been used to cast a vote.', 'warning')
            return redirect(url_for('voter_login'))
        
        # New Step: Redirect to face scan page
        return redirect(url_for('voter_face_scan', user_id=voter['user_id']))

    return render_template('voter_login.html')

@app.route('/voter/face_scan/<int:user_id>')
def voter_face_scan(user_id):
    """Renders the face scanning page for the voter."""
    voter = next((u for u in users_db if u['user_id'] == user_id), None)
    if not voter:
        return redirect(url_for('voter_login'))
    return render_template('voter_face_scan.html', voter=voter)

@app.route('/voter/verify/<int:user_id>')
def verify_voter_status(user_id):
    """This route is called after the simulated face scan is 'complete'."""
    voter = next((u for u in users_db if u['user_id'] == user_id), None)
    if not voter:
        return redirect(url_for('voter_login'))

    # Original logic is now here: Check identity status AFTER face scan
    if voter['identity_status'] == 'verified':
        return redirect(url_for('cast_vote', user_id=voter['user_id']))
    else:
        return render_template('verification_failed.html', voter=voter)

@app.route('/vote/<int:user_id>', methods=['GET', 'POST'])
def cast_vote(user_id):
    voter = next((u for u in users_db if u['user_id'] == user_id), None)
    if not voter or voter['has_voted']:
        flash('Invalid voter or this person has already voted.', 'danger')
        return redirect(url_for('index'))

    if request.method == 'POST':
        candidate_id = request.form.get('candidate_id')
        if not candidate_id:
            flash('Please select a candidate to vote for.', 'warning')
            return render_template('vote.html', candidates=candidates_db, voter=voter)
        
        votes_db.append({'candidate_id': int(candidate_id), 'timestamp': datetime.datetime.now()})
        voter['has_voted'] = True
        return redirect(url_for('confirmation'))

    return render_template('vote.html', candidates=candidates_db, voter=voter)

@app.route('/confirmation')
def confirmation():
    return render_template('confirmation.html')

## --- Admin Workflow ---
@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        admin_id = request.form['admin_id'].strip().upper()
        admin = find_user_by_voter_id(admin_id)
        if admin and admin['role'] == 'officer':
            session['admin_id'] = admin['user_id']
            session['admin_name'] = admin['name']
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid Admin ID or access denied.', 'danger')
    return render_template('admin_login.html')

@app.route('/admin/dashboard')
def admin_dashboard():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin_dashboard.html')

@app.route('/admin/bypass', methods=['POST'])
def admin_bypass():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    
    voter_id = request.form['voter_id'].strip().upper()
    reason = request.form['reason']
    voter = find_user_by_voter_id(voter_id)

    if not voter:
        flash(f'Voter with ID {voter_id} not found.', 'danger')
    elif voter['has_voted']:
        flash(f'Voter {voter["name"]} has already voted.', 'warning')
    else:
        log_admin_action(session['admin_id'], voter['user_id'], 'bypass_trigger', reason)
        flash(f'Bypass approved for {voter["name"]}. Directing to ballot.', 'success')
        voter['identity_status'] = 'admin_bypass'
        return redirect(url_for('cast_vote', user_id=voter['user_id']))

    return redirect(url_for('admin_dashboard'))

@app.route('/admin/turnout')
def turnout():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    total_voters = sum(1 for u in users_db if u['role'] == 'voter')
    voted_count = sum(1 for u in users_db if u['role'] == 'voter' and u['has_voted'])
    turnout_percentage = (voted_count / total_voters * 100) if total_voters > 0 else 0
    return render_template('turnout.html', voted_count=voted_count, total_voters=total_voters, turnout_percentage=turnout_percentage)

@app.route('/admin/audit_log')
def audit_log():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('audit_log.html', logs=audit_log_db)

@app.route('/admin/logout')
def logout():
    session.clear()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)

