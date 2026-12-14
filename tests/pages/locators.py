from selenium.webdriver.common.by import By

class MainPageLocators:
    LOGIN_LINK = (By.CSS_SELECTOR, 'a[href="/login"]')

class LoginPageLocators:
    LOGIN_FORM = (By.CSS_SELECTOR, ".card.auth-card.p-4.p-md-5")
    CUSTOMER_BTN = (By.CSS_SELECTOR, "label[for='role_customer']")
    EMPLOYEE_BTN = (By.CSS_SELECTOR, "label[for='role_employee']")
    LOGIN_EMAIL = (By.CSS_SELECTOR, "#email")
    LOGIN_PASSWORD = (By.CSS_SELECTOR, "#password")
    LOGIN_BTN = (By.CSS_SELECTOR, ".btn.btn-primary.w-100.mb-2")
    REGISTER_LINK = (By.CSS_SELECTOR, 'a[href="/register"]')

class RegisterPageLocators:
    REGISTER_FORM = (By.CSS_SELECTOR, ".card.auth-card.p-4.p-md-5")
    REGISTER_EMAIL = (By.CSS_SELECTOR, "#email")
    REGISTER_USERNAME = (By.CSS_SELECTOR, "#username")
    REGISTER_NAME = (By.CSS_SELECTOR, "#first_name")
    REGISTER_LAST_NAME = (By.CSS_SELECTOR, "#last_name")
    REGISTER_PASSWORD = (By.CSS_SELECTOR, "#password")
    REGISTER_PASSWORD_CONFIRM = (By.CSS_SELECTOR, "#password_confirm")
    REGISTER_SUBMIT_BTN = (By.CSS_SELECTOR, ".btn.btn-primary.w-100")

class ProfilePageLocators:
    LOGOUT_BUTTON = (By.CSS_SELECTOR, 'a[href="/logout"]')
