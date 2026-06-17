import streamlit as st
import pandas as pd
from datetime import datetime
from supabase import create_client, Client

# Set page configuration safely
st.set_page_config(page_title="SEM-PARTNER", page_icon="📚", layout="wide")

# --- DATABASE SETUP ---
# Connected directly to your personal Supabase Project URL and Public Key
SUPABASE_URL = "https://dfbtvlbexbmhwtnejric.supabase.co"
SUPABASE_KEY = "sb_publishable_pElR6R9CMSxJJWjJF7_FkQ_8yYf5ftH"
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Initialize global session states for tracking cloud logins
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "user_email" not in st.session_state:
    st.session_state.user_email = None

# --- AUTHENTICATION SCREEN ---
if not st.session_state.logged_in:
    st.title("📚 Welcome to SEM-PARTNER")
    st.caption("Please log in or create a global account to manage your university schedule.")
    
    # This creates the two tabs so anyone in the world can sign up manually!
    auth_tab1, auth_tab2 = st.tabs(["🔒 Login", "📝 Sign Up / Register"])
    
    # 1. LOGIN FORM
    with auth_tab1:
        with st.form("login_form"):
            login_email = st.text_input("Email Address / Username")
            login_password = st.text_input("Password", type="password")
            login_btn = st.form_submit_button("Login")
            
            if login_btn:
                try:
                    # Logs in using Supabase Cloud Auth engine
                    res = supabase.auth.sign_in_with_password({"email": login_email, "password": login_password})
                    st.session_state.logged_in = True
                    st.session_state.user_email = login_email
                    st.success("Logged in successfully! 🚀")
                    st.rerun()
                except Exception as e:
                    st.error(f"Login Failed: {e}")
                    
    # 2. SIGN UP FORM (This is what you needed!)
    with auth_tab2:
        with st.form("signup_form"):
            new_email = st.text_input("Enter Your Real Email Address")
            new_password = st.text_input("Create a Secure Password (min 6 characters)", type="password")
            signup_btn = st.form_submit_button("Create My Account 🎉")
            
            if signup_btn:
                if len(new_password) < 6:
                    st.error("Password must be at least 6 characters long.")
                else:
                    try:
                        # Registers the user directly into your Supabase project list
                        res = supabase.auth.sign_up({"email": new_email, "password": new_password})
                        st.success("Account created! You can now switch over to the 'Login' tab to access your app.")
                    except Exception as e:
                        st.error(f"Registration Failed: {e}")

# --- MAIN APP BEGINS IF LOGGED IN ---
else:
    username = st.session_state.user_email  # Dynamically scopes all data to the logged-in email
    
    # Sidebar control
    if st.sidebar.button("Logout 🚪"):
        supabase.auth.sign_out()
        st.session_state.logged_in = False
        st.session_state.user_email = None
        st.session_state.pop("data_loaded", None)  # Reset data cache flag
        st.rerun()
        
    st.sidebar.title("Profile Connection")
    st.sidebar.caption(f"Logged in as: {username}")

    st.title("📚 SEM-PARTNER")
    st.caption("Your ultimate academic hub for managing schedules, deadlines, and grades.")

    # --- PULL USER DATA FROM DATABASE ONCE LOGGED IN ---
    if "data_loaded" not in st.session_state:
        # Load Timetable
        tt_res = supabase.table('timetables').select('*').eq('username', username).execute()
        st.session_state.timetable = [{
            "Subject": r["subject"], "Day": r["day"], "Time": r["time"], "original_row_order": r["original_row_order"]
        } for r in tt_res.data]

        # Load Assignments
        as_res = supabase.table('assignments').select('*').eq('username', username).execute()
        st.session_state.assignments = [{
            "Task": r["task"], "Type": r["type"], "Due Date": r["due_date"], "Completed": r["completed"]
        } for r in as_res.data]

        # Load Semesters
        sem_res = supabase.table('semesters').select('*').eq('username', username).execute()
        sem_dict = {}
        if not sem_res.data:
            sem_dict = {"Semester 1": []}
        else:
            for r in sem_res.data:
                s_name = r["sem_name"]
                if s_name not in sem_dict:
                    sem_dict[s_name] = []
                sem_dict[s_name].append({
                    "name": r["course_name"], "grade_letter": r["grade_letter"], "grade": r["grade_val"], "credits": r["credits"]
                })
        st.session_state.semesters = sem_dict
        st.session_state.data_loaded = True

    # Navigation Tabs
    tab1, tab2, tab3 = st.tabs(["📅 Weekly Schedule", "📝 Assignments & Exams", "🧮 GPA Calculator"])

    # --- TAB 1: TIMETABLE ---
    with tab1:
        st.header("Weekly Timetable")
        
        st.subheader("📥 Bulk Upload Timetable")
        uploaded_file = st.file_uploader("Upload an Excel (.xlsx) or CSV file of your timetable", type=["csv", "xlsx"])
        
        if uploaded_file is not None:
            try:
                if uploaded_file.name.endswith('.csv'):
                    df_upload = pd.read_csv(uploaded_file)
                else:
                    df_upload = pd.read_excel(uploaded_file)
                    
                df_upload.columns = df_upload.columns.str.strip()
                days_found = [col for col in df_upload.columns if col in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]]
                
                if "Time" in df_upload.columns and len(days_found) > 0:
                    if st.button("✅ Import Grid Layout Schedule"):
                        new_classes = []
                        db_batch = []
                        
                        for row_idx, row in df_upload.iterrows():
                            raw_time_slot = str(row["Time"]).strip()
                            for day_col in days_found:
                                subject_name = row[day_col]
                                if pd.notna(subject_name):
                                    subject_str = str(subject_name).strip()
                                    if subject_str not in ["", "-", "BREAK"]:
                                        item = {
                                            "Subject": subject_str,
                                            "Day": day_col,
                                            "Time": raw_time_slot,
                                            "original_row_order": int(row_idx)
                                        }
                                        new_classes.append(item)
                                        db_batch.append({
                                            "username": username,
                                            "subject": subject_str,
                                            "day": day_col,
                                            "time": raw_time_slot,
                                            "original_row_order": int(row_idx)
                                        })
                        
                        if db_batch:
                            supabase.table('timetables').insert(db_batch).execute()
                        
                        st.session_state.timetable.extend(new_classes)
                        st.success(f"Successfully imported {len(new_classes)} classes to your account! 🎉")
                        st.rerun()
                else:
                    st.error(f"Could not parse layout. Ensure you have a 'Time' column and day columns.")
            except Exception as e:
                st.error(f"Error parsing file: {e}")
                
        st.divider()
        
        st.subheader("➕ Add Class Manually")
        with st.form("add_class_form", clear_on_submit=True):
            col1, col2, col3 = st.columns([2, 1, 1])
            with col1:
                subject = st.text_input("Subject Name", placeholder="e.g., Computer Networks")
            with col2:
                day = st.selectbox("Day", ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])
            with col3:
                time_slot = st.text_input("Class Time / Range", placeholder="e.g., 9:20-10:10")
            
            submit_class = st.form_submit_button("➕ Add Class")
            if submit_class and subject and time_slot:
                next_order = len(st.session_state.timetable)
                
                supabase.table('timetables').insert({
                    "username": username, "subject": subject, "day": day, "time": time_slot.strip(), "original_row_order": next_order
                }).execute()
                
                st.session_state.timetable.append({
                    "Subject": subject, "Day": day, "Time": time_slot.strip(), "original_row_order": next_order
                })
                st.success(f"Added {subject} on {day}!")
                st.rerun()

        # Display Timetable
        if st.session_state.timetable:
            df_time = pd.DataFrame(st.session_state.timetable)
            days_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
            
            cols = st.columns(3)
            for idx, current_day in enumerate(days_order):
                day_classes = df_time[df_time["Day"] == current_day]
                if not day_classes.empty:
                    with cols[idx % 3]:
                        st.subheader(f"🗓️ {current_day}")
                        day_classes = day_classes.sort_values(by="original_row_order")
                        for _, row in day_classes.iterrows():
                            st.markdown(f"**{row['Subject']}** \n⏰ {row['Time']}")
                        st.divider()
            
            if st.button("🗑️ Clear Entire Schedule"):
                supabase.table('timetables').delete().eq('username', username).execute()
                st.session_state.timetable = []
                st.rerun()
        else:
            st.info("No classes added yet. Upload your file above to see it in action! 🌴")

    # --- TAB 2: ASSIGNMENT TRACKER ---
    with tab2:
        st.header("Assignments & Exams Tracker")
        
        with st.form("add_task_form", clear_on_submit=True):
            col1, col2, col3 = st.columns([2, 1, 1])
            with col1:
                task_title = st.text_input("Task Description", placeholder="e.g., Physics Lab Report")
            with col2:
                task_type = st.selectbox("Type", ["📝 Assignment", "🎯 Exam", "💻 Project"])
            with col3:
                due_date = st.date_input("Due Date")
                
            submit_task = st.form_submit_button("➕ Add Task")
            if submit_task and task_title:
                due_str = due_date.strftime("%Y-%m-%d")
                
                supabase.table('assignments').insert({
                    "username": username, "task": task_title, "type": task_type, "due_date": due_str, "completed": False
                }).execute()
                
                st.session_state.assignments.append({
                    "Task": task_title, "Type": task_type, "Due Date": due_str, "Completed": False
                })
                st.success(f"Added task: {task_title}")
                st.rerun()

        if st.session_state.assignments:
            st.session_state.assignments = sorted(st.session_state.assignments, key=lambda x: x['Due Date'])
            
            for idx, task in enumerate(st.session_state.assignments):
                col1, col2, col3 = st.columns([3, 1, 0.5])
                with col1:
                    status_emoji = "✅" if task["Completed"] else "⏳"
                    st.markdown(f"### {status_emoji} {task['Task']}")
                    st.caption(f"{task['Type']} | Due: {task['Due Date']}")
                with col2:
                    if st.button("Mark Done" if not task["Completed"] else "Undo", key=f"check_{idx}"):
                        new_status = not task["Completed"]
                        supabase.table('assignments').update({"completed": new_status}).eq('username', username).eq('task', task['Task']).execute()
                        st.session_state.assignments[idx]["Completed"] = new_status
                        st.rerun()
                with col3:
                    if st.button("❌", key=f"del_{idx}"):
                        supabase.table('assignments').delete().eq('username', username).eq('task', task['Task']).execute()
                        st.session_state.assignments.pop(idx)
                        st.rerun()
                st.divider()
        else:
            st.info("No deadlines looming ahead! You're completely caught up. 🎯")

    # --- TAB 3: GPA CALCULATOR ---
    with tab3:
        st.header("GPA & CGPA Calculator")
        grade_map = {"S": 10, "A": 9, "B": 8, "C": 7, "D": 6, "E": 5, "F": 0}
        
        if st.button("➕ Add New Semester"):
            new_sem_num = len(st.session_state.semesters) + 1
            st.session_state.semesters[f"Semester {new_sem_num}"] = []
            st.rerun()

        total_points, total_credits = 0, 0
        
        for sem_name, courses in st.session_state.semesters.items():
            st.subheader(f"🎬 {sem_name}")
            
            with st.form(f"form_{sem_name}", clear_on_submit=True):
                c1, c2, c3 = st.columns([2, 1, 1])
                with c1:
                    c_name = st.text_input("Course Name", placeholder="e.g., Mathematics", key=f"name_{sem_name}")
                with c2:
                    c_grade = st.selectbox("Grade Obtained", list(grade_map.keys()), key=f"grade_{sem_name}")
                with c3:
                    c_credit = st.selectbox("Credits", [1, 2, 3, 4, 5], index=2, key=f"credit_{sem_name}")
                    
                add_c_btn = st.form_submit_button("Add Course")
                if add_c_btn and c_name:
                    supabase.table('semesters').insert({
                        "username": username, "sem_name": sem_name, "course_name": c_name, "grade_letter": c_grade, "grade_val": grade_map[c_grade], "credits": c_credit
                    }).execute()
                    
                    st.session_state.semesters[sem_name].append({
                        "name": c_name, "grade": grade_map[c_grade], "grade_letter": c_grade, "credits": c_credit
                    })
                    st.rerun()

            sem_points, sem_credits = 0, 0
            if courses:
                for course in courses:
                    st.text(f"🔹 {course['name']} — Grade: {course['grade_letter']} ({course['grade']} Pts) | Credits: {course['credits']}")
                    sem_points += course["grade"] * course["credits"]
                    sem_credits += course["credits"]
                    total_points += course["grade"] * course["credits"]
                    total_credits += course["credits"]
                
                sem_gpa = sem_points / sem_credits if sem_credits > 0 else 0
                st.markdown(f"**{sem_name} GPA: `{sem_gpa:.2f}`**")
            else:
                st.caption("No courses added yet for this semester.")
            st.divider()

        cgpa = total_points / total_credits if total_credits > 0 else 0.0
        st.sidebar.metric(label="Overall CGPA 🌟", value=f"{cgpa:.2f}")