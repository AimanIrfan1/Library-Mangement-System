# DevOps Project: Smart Library Management System

**Flow:** Code → GitHub → Jenkins (har minute check) → Build → Test → Deploy → Verify

**Login:** `admin` / `library123` , **URL:** http://localhost:8081

**Features:** admin login, dashboard (totals, overdue, fine, category chart), books (add, search, delete), members, issue/return, Rs 10 per day late fine.

| Container | Kaam |
|---|---|
| frontend (Nginx) | UI dikhata he, /api requests backend ko bhejta he |
| backend (Flask) | Login, books, members, loans ka logic |
| db (PostgreSQL) | Books, members, loans save karta he |
| redis | Login sessions aur dashboard cache |

## Agar purana Notice Board chala chuki/chuke hain (pehle ye karein)
1. **Purani** `devops-notice-board` folder me: `docker compose down -v` (zaroori, warna port 8081 busy rahega)
2. Nayi zip ki `library` folder ke andar ki **saari files** purani folder me paste karein, **Replace** karein (`.git` folder ko na chherein)
3. `docker compose up -d --build` se check karein
4. `git add .` , `git commit -m "Smart Library system"` , `git push`
5. Jenkins job pehle se bani he to build khud chalegi. Nahi bani to Step 4 se aage karein
6. Optional: GitHub Settings me repo ka naam `smart-library` karein aur Jenkins job me naya URL dein

## Step 1: Software install (jo nahi he)
1. Docker Desktop (install ke baad open rakhein, "Engine running" hona chahiye)
2. Git
3. GitHub account

## Step 2: Project local chala kar check karein
Zip extract karein, `library` folder me terminal kholein:

    docker compose up -d --build

Browser: http://localhost:8081 , login karke ek book issue karein.

## Step 3: GitHub par upload
GitHub par **New repository**, naam `smart-library`, **Public**, README add na karein. Phir (USERNAME apna likhein):

    git init
    git add .
    git commit -m "Smart Library: initial version"
    git branch -M main
    git remote add origin https://github.com/USERNAME/smart-library.git
    git push -u origin main

Agar git naam/email mange:

    git config --global user.name "Your Name"
    git config --global user.email "you@example.com"

## Step 4: Jenkins start karein

    cd jenkins
    docker compose up -d --build
    docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword

1. http://localhost:8080 kholein, password paste karein
2. **Install suggested plugins**
3. Admin user banayein

## Step 5: Pipeline job banayein
1. **New Item** → naam `library-pipeline` → **Pipeline** → OK
2. Neeche **Pipeline** section: Definition = **Pipeline script from SCM**
3. SCM = **Git**
4. Repository URL = apni GitHub repo ka URL
5. Branch = `*/main`
6. Script Path = `Jenkinsfile`
7. **Save** → **Build Now** (pehli baar manual zaroori he, is se auto trigger on hota he)

## Step 6: Automation demo (sab se important)
1. `frontend/index.html` me `Version 1` ko `Version 2` karein
2. Phir:

        git add .
        git commit -m "Update to version 2"
        git push

3. Kuch click na karein. 1-2 minute me naya build khud start hoga
4. http://localhost:8081 refresh karein, Version 2 dikhega

## Step 7: Screenshots (portal ke liye)
1. GitHub repo ki files
2. GitHub commit history
3. Jenkins job ki Git configuration
4. `docker ps` (4 app containers + Jenkins)
5. Pehla successful build, stages ke sath (Stage View)
6. Console Output jahan `Finished: SUCCESS` ho
7. Website Version 1 (Step 6 se **pehle** lein)
8. Automatic build, jisme "Started by an SCM change" likha ho
9. Website Version 2
10. Git Polling Log (job ke side menu me)

## Viva questions
**DevOps kya he?** Development aur Operations ko mila kar software jaldi aur reliably deliver karne ka tareeqa, automation ke sath.

**CI/CD kya he?** CI: har code change par build aur test. CD: pass hone ke baad deploy. Hamari pipeline dono karti he.

**Container aur VM me farq?** Container host ka kernel share karta he, is liye halka aur fast he. VM me poora alag OS hota he.

**Image aur container?** Image template he, container us ka running instance.

**Dockerfile kya he?** Image banane ki instructions.

**Docker Compose kyun?** Multiple containers ek file aur ek command se chalane ke liye.

**Containers aapas me kaise baat karte hain?** Compose ka network banta he, service name hostname hota he (`db`, `redis`, `backend`).

**Volume kyun?** Container delete ho to bhi database ka data bacha rahe.

**Jenkinsfile kya he?** Pipeline as code, repo ke andar rehta he.

**Stages kya karte hain?** Build: images banana. Test: unit tests. Deploy: containers chalana. Verify: health check. Code checkout Jenkins shuru me khud karta he.

**Build automatically kaise hota he?** Poll SCM: Jenkins har minute GitHub check karta he, naya commit ho to build.

**Webhook aur polling me farq?** Webhook me GitHub khud Jenkins ko batata he. Polling me Jenkins poochta he. Hamara Jenkins localhost par he, GitHub wahan tak nahi pohanch sakta, is liye polling use ki.

**Test fail ho to?** Pipeline ruk jati he, Deploy nahi hota, purana version chalta rehta he.

**docker.sock mount kyun?** Taake Jenkins container host ke Docker se containers bana sake. Ye lab ke liye theek he, production me security risk he.

**Redis kyun?** Fast in-memory store. Login token 1 ghante ke liye aur dashboard data 30 seconds ke liye rakhta he.

**Fine kaise calculate hota he?** Due date (14 din) ke baad har din Rs 10.

**Ek hi aakhri copy do logon ko issue ho sakti he?** Nahi, issue karte waqt book ki row lock hoti he (`FOR UPDATE`).

**Tables kaun banata he?** Backend start hote waqt `init_db()` tables aur sample data banata he.

**SQL injection se bachao?** Parameterized queries use ki hain.

**Improvements?** Webhook, passwords ko Jenkins credentials / .env me rakhna, Docker Hub par image push, cloud deployment.

## Agar error aaye
- **port is already allocated:** 8081 ya 8080 koi aur use kar raha he, compose file me left wala number badlein
- **Cannot connect to Docker daemon:** Docker Desktop open karein
- **Jenkins "Couldn't find any revision":** branch `*/main` check karein
- **Auto build nahi hua:** ek baar Build Now chala hona chahiye; job ka Git Polling Log dekhein
- Koi aur error ho to Console Output ki aakhri 20-30 lines bhej dein
