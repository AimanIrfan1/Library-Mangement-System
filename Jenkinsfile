pipeline {
    agent any

    // Jenkins checks GitHub every minute and builds when there is a new commit
    triggers {
        pollSCM('* * * * *')
    }

    stages {
        stage('Build Images') {
            steps {
                sh 'docker compose build'
            }
        }
        stage('Test') {
            steps {
                sh 'docker compose run --rm --no-deps backend python -m unittest -v'
            }
        }
        stage('Deploy') {
            steps {
                sh 'docker compose up -d --wait'
                // restart nginx so it picks up the new backend container
                sh 'docker compose restart frontend'
            }
        }
        stage('Verify') {
            steps {
                sh 'sleep 5'
                sh 'docker compose exec -T frontend wget -qO- http://127.0.0.1/api/health'
                sh 'docker compose ps'
            }
        }
    }

    post {
        success { echo 'Deployment successful: http://localhost:8081' }
        failure { sh 'docker compose logs --tail=50' }
    }
}
