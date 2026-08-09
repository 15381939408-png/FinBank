pipeline {
  agent any
  environment {
    APP_ENV = 'test'
    DATABASE_URL = 'sqlite:///./artifacts/jenkins-finbank.db'
    RUN_UI = 'true'
    HEADLESS = 'true'
  }
  stages {
    stage('Install') {
      steps {
        script {
          if (isUnix()) { sh 'python3.12 -m pip install -e ".[test]"' }
          else { bat 'py -3.12 -m pip install -e ".[test]"' }
        }
      }
    }
    stage('Static checks') {
      steps {
        script {
          if (isUnix()) { sh 'python3.12 -m ruff check finbank automation tests && python3.12 -m black --check finbank automation tests' }
          else { bat 'py -3.12 -m ruff check finbank automation tests && py -3.12 -m black --check finbank automation tests' }
        }
      }
    }
    stage('API and database') {
      steps {
        script {
          if (isUnix()) { sh 'python3.12 -m pytest -m "unit or api or db" --alluredir=artifacts/allure-results' }
          else { bat 'py -3.12 -m pytest -m "unit or api or db" --alluredir=artifacts/allure-results' }
        }
      }
    }
    stage('Chrome UI and E2E') {
      steps {
        script {
          if (isUnix()) { sh 'python3.12 -m pytest -m "ui or e2e" --alluredir=artifacts/allure-results' }
          else { bat 'py -3.12 -m pytest -m "ui or e2e" --alluredir=artifacts/allure-results' }
        }
      }
    }
  }
  post {
    always {
      archiveArtifacts artifacts: 'artifacts/**/*', allowEmptyArchive: true
      allure includeProperties: false, jdk: '', results: [[path: 'artifacts/allure-results']]
    }
  }
}

