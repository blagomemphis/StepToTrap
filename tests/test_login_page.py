from tests.pages.login_page import LoginPage
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from tests.pages.profile_page import ProfilePage


class TestLoginPage:
    def test_guest_should_see_login_form(self, browser):
        link = "http://127.0.0.1:5001/login"
        page = LoginPage(browser, link)
        page.open()
        assert page.should_be_login_form(), "Форма входа не найдена"

    def test_guest_can_login(self, browser):
        link = "http://127.0.0.1:5001/login"
        page = LoginPage(browser, link)
        page.open()
        page.login_data("client@gmail.com", "password123")

        profile_page = ProfilePage(browser, link)

        is_profile_page_true = WebDriverWait(browser, 10).until(
            lambda d: profile_page.should_be_profile_url()
        )

        assert is_profile_page_true, "Пользователь не перешел в личный кабинет"

        profile_page.should_be_logout_btn()

    def test_guest_login_with_wrong_password(self, browser):
        link = "http://127.0.0.1:5001/login"
        page = LoginPage(browser, link)
        page.open()
        page.login_data("client@gmail.com", "password12")

        alert = WebDriverWait(browser, 10).until(
            EC.alert_is_present()
        )
        assert "Неверные данные для входа" in alert.text
        alert.accept()

    def test_guest_can_go_to_register_page(self, browser):
        link = "http://127.0.0.1:5001/login"
        page = LoginPage(browser, link)
        page.open()
        page.go_to_register_page()
        WebDriverWait(browser, 10).until(
            EC.url_contains("/register")
        )