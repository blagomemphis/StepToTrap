from tests.pages.locators import ProfilePageLocators
from tests.pages.login_page import LoginPage
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from tests.pages.profile_page import ProfilePage
import time

class TestUserCanLogout:
    def test_user_can_logout(self, authorized_user):
        authorized_user.logout()
        authorized_user.wait(EC.url_to_be("http://127.0.0.1:5001/"))
        authorized_user.browser.get("http://127.0.0.1:5001/profile")
        authorized_user.wait(EC.url_contains("/login"))

