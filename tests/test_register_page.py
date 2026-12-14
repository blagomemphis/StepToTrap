from tests.pages.profile_page import ProfilePage
from tests.pages.login_page import LoginPage
from selenium.webdriver.support.wait import WebDriverWait
import uuid

class TestRegisterPage():
    def test_guest_should_see_register_form(self, register_page):
        assert register_page.should_be_register_url(), "Не удалось перейти на форму регистрации"
        assert register_page.should_be_register_form(), "Форма регистрации не найдена"

    def test_guest_can_register(self, browser, register_page):
        unique = int(uuid.uuid4())
        email = f"test_{unique}@example.com"
        password = "password123"
        register_page.register_user(email, f"test_{unique}", "test", "client", password, password)

        alert_text = register_page.get_alert_text()
        assert "Регистрация успешна! Перенаправляем на вход..." in alert_text, "Ошибка регистрации"

        login_link ="http://127.0.0.1:5001/login"
        profile_link = "http://127.0.0.1:5001/profile"
        login_page = LoginPage(browser, login_link)
        login_page.open()
        login_page.login_data(email, password)
        profile_page = ProfilePage(browser, profile_link)
        assert profile_page.should_be_profile_url()

    def test_guest_cannot_register_with_existing_email(self, register_page):
        unique = int(uuid.uuid4())
        email = f"test_{unique}@example.com"
        password = "password123"
        register_page.register_user(email, f"test_{unique}", "test", "client", password, password)

        alert_text = register_page.get_alert_text()
        assert "Регистрация успешна! Перенаправляем на вход..." in alert_text, "Ошибка регистрации"

        register_page.open()
        register_page.register_user(email, f"testt_{unique}", "testt", "clientt", password, password)

        alert_text = register_page.get_alert_text()
        assert "Email или имя пользователя уже существуют" in alert_text, "Не появилось сообщение о существующем email или имени пользователя"

    def test_guest_cannot_register_with_different_passwords(self, register_page):
        unique = int(uuid.uuid4())
        email = f"test_{unique}@example.com"
        password = "password123"
        wrong_password = "password1234"
        register_page.register_user(email, f"test_{unique}", "ttest", "cclient", password, wrong_password)

        alert_text = register_page.get_alert_text()
        assert "Пароли не совпадают!" in alert_text, "Не появилось сообщение о несовпадении паролей"