from .base_page import BasePage
from .locators import RegisterPageLocators
from selenium.webdriver.support import expected_conditions as EC

class RegisterPage(BasePage):
    def should_be_register_page(self):
        self.should_be_register_url()
        self.should_be_register_form()

    def should_be_register_url(self):
        return "/register" in self.browser.current_url

    def should_be_register_form(self):
        return self.is_element_present(*RegisterPageLocators.REGISTER_FORM)

    def register_user(self, email, username, name, lname, password, confirm_password):

        reg_email = self.wait(EC.visibility_of_element_located(RegisterPageLocators.REGISTER_EMAIL))
        reg_email.send_keys(email)
        reg_username = self.wait(EC.visibility_of_element_located(RegisterPageLocators.REGISTER_USERNAME))
        reg_username.send_keys(username)
        reg_name = self.wait(EC.visibility_of_element_located(RegisterPageLocators.REGISTER_NAME))
        reg_name.send_keys(name)
        reg_last_name = self.wait(EC.visibility_of_element_located(RegisterPageLocators.REGISTER_LAST_NAME))
        reg_last_name.send_keys(lname)
        reg_password = self.wait(EC.visibility_of_element_located(RegisterPageLocators.REGISTER_PASSWORD))
        reg_password.send_keys(password)
        reg_confirm_password = self.wait(EC.visibility_of_element_located(RegisterPageLocators.REGISTER_PASSWORD_CONFIRM))
        reg_confirm_password.send_keys(confirm_password)
        reg_sub_btn = self.wait(EC.element_to_be_clickable(RegisterPageLocators.REGISTER_SUBMIT_BTN))
        reg_sub_btn.click()
