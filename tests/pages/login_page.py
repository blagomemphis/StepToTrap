from .base_page import BasePage
from .locators import LoginPageLocators
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

class LoginPage(BasePage):
    def should_be_login_url(self):
        return "login" in self.browser.current_url

    def should_be_login_form(self):
        return self.is_element_present(*LoginPageLocators.LOGIN_FORM)

    def login_data(self, email, password):
        customer_btn = self.wait(EC.element_to_be_clickable(LoginPageLocators.CUSTOMER_BTN))
        customer_btn.click()
        email_field = self.wait(EC.visibility_of_element_located(LoginPageLocators.LOGIN_EMAIL))
        email_field.send_keys(email)
        password_field = self.wait(EC.visibility_of_element_located(LoginPageLocators.LOGIN_PASSWORD))
        password_field.send_keys(password)
        submit_btn = self.wait(EC.element_to_be_clickable(LoginPageLocators.LOGIN_BTN))
        submit_btn.click()

    def go_to_register_page(self):
        register_link = self.browser.find_element(*LoginPageLocators.REGISTER_LINK)
        register_link.click()