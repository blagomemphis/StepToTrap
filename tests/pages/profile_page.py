from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from tests.pages.base_page import BasePage
from tests.pages.locators import ProfilePageLocators

class ProfilePage(BasePage):
    def should_be_profile_url(self):
        return self.wait(EC.url_contains("/profile"))

    def should_be_logout_btn(self):
        return self.wait(EC.visibility_of_element_located(ProfilePageLocators.LOGOUT_BUTTON))

    def logout(self):
        logout_btn = self.wait(EC.element_to_be_clickable(ProfilePageLocators.LOGOUT_BUTTON))
        logout_btn.click()