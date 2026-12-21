
const passwordInput = document.getElementById("password");

const togglePassword = document.getElementById(
    "togglePassword"
);

togglePassword.addEventListener("click", function () {

    const showPassword =
        passwordInput.type === "password";

    passwordInput.type = showPassword
        ? "text"
        : "password";

    togglePassword.innerHTML = showPassword
        ? '<i class="fa-regular fa-eye-slash"></i>'
        : '<i class="fa-regular fa-eye"></i>';

    togglePassword.setAttribute(
        "aria-label",
        showPassword ? "Hide password" : "Show password"
    );

    togglePassword.setAttribute(
        "aria-pressed",
        String(showPassword)
    );

});
