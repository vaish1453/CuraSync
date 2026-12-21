
const phoneSection = document.getElementById("phoneSection");
const otpSection = document.getElementById("otpSection");

const phoneForm = document.getElementById("phoneForm");
const otpForm = document.getElementById("otpForm");

const phoneInput = document.getElementById("phone");

const phoneError = document.getElementById("phoneError");
const otpError = document.getElementById("otpError");
const otpSuccess = document.getElementById("otpSuccess");

const sendOtpButton = document.getElementById("sendOtpButton");
const verifyOtpButton = document.getElementById("verifyOtpButton");
const resendOtpButton = document.getElementById("resendOtpButton");

const changePhoneButton = document.getElementById("changePhoneButton");
const displayPhone = document.getElementById("displayPhone");
const resendTimer = document.getElementById("resendTimer");

const otpInputs = document.querySelectorAll(".otp-inputs input");

let currentPhone = "";
let countdownInterval = null;
let busy = false;


// CSRF TOKEN

function getCSRFToken() {

    return document.querySelector(
        "[name=csrfmiddlewaretoken]"
    ).value;

}


// API REQUEST

async function postRequest(url, data) {

    const response = await fetch(url, {

        method: "POST",

        credentials: "same-origin",

        headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCSRFToken()
        },

        body: JSON.stringify(data)

    });

    const contentType =
        response.headers.get("content-type") || "";

    if (!contentType.includes("application/json")) {

        throw new Error(
            "Unexpected server response. Refresh and try again."
        );

    }

    const result = await response.json();

    if (!response.ok || !result.success) {

        throw new Error(
            result.message || "Request failed."
        );

    }

    return result;

}


// MOBILE NUMBER VALIDATION

phoneInput.addEventListener("input", function () {

    this.value = this.value
        .replace(/\D/g, "")
        .slice(0, 10);

    phoneError.textContent = "";

});


// SEND OTP

phoneForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    if (busy) return;

    const phone = phoneInput.value.trim();

    if (!/^[6-9]\d{9}$/.test(phone)) {

        phoneError.textContent =
            "Enter a valid 10-digit mobile number.";

        return;

    }

    currentPhone = "+91" + phone;

    phoneError.textContent = "";

    busy = true;

    sendOtpButton.disabled = true;

    sendOtpButton.textContent = "Sending OTP...";

    try {

        await postRequest(
            "/api/auth/send-otp/",
            {
                phone: currentPhone
            }
        );

        phoneSection.hidden = true;
        otpSection.hidden = false;

        displayPhone.textContent = currentPhone;

        clearOtpInputs();

        otpError.textContent = "";

        otpSuccess.textContent =
            "Verification code generated successfully.";

        otpInputs[0].focus();

        startResendTimer();

    } catch (error) {

        phoneError.textContent = error.message;

    } finally {

        busy = false;

        sendOtpButton.disabled = false;

        sendOtpButton.innerHTML =
            'Send OTP <i class="fa-solid fa-arrow-right"></i>';

    }

});


// OTP INPUT BEHAVIOUR

otpInputs.forEach((input, index) => {

    input.addEventListener("input", function () {

        this.value = this.value
            .replace(/\D/g, "")
            .slice(0, 1);

        otpError.textContent = "";
        otpSuccess.textContent = "";

        if (this.value && index < otpInputs.length - 1) {

            otpInputs[index + 1].focus();

        }

    });

    input.addEventListener("keydown", function (event) {

        if (
            event.key === "Backspace" &&
            !this.value &&
            index > 0
        ) {

            otpInputs[index - 1].focus();

        }

    });

    input.addEventListener("paste", function (event) {

        event.preventDefault();

        const pastedCode = event.clipboardData
            .getData("text")
            .replace(/\D/g, "")
            .slice(0, 6);

        if (!pastedCode) return;

        clearOtpInputs();

        pastedCode.split("").forEach((digit, position) => {

            otpInputs[position].value = digit;

        });

        otpInputs[
            Math.min(pastedCode.length, 5)
        ].focus();

        otpError.textContent = "";

    });

});


// CLEAR OTP INPUTS

function clearOtpInputs() {

    otpInputs.forEach(input => {

        input.value = "";

    });

}


// VERIFY OTP

otpForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    if (busy) return;

    const otp = Array.from(otpInputs)
        .map(input => input.value)
        .join("");

    if (!/^\d{6}$/.test(otp)) {

        otpError.textContent =
            "Enter the complete six-digit OTP.";

        return;

    }

    otpError.textContent = "";
    otpSuccess.textContent = "";

    busy = true;

    verifyOtpButton.disabled = true;
    changePhoneButton.disabled = true;
    resendOtpButton.disabled = true;

    verifyOtpButton.textContent = "Verifying...";

    try {

        const result = await postRequest(
            "/api/auth/verify-otp/",
            {
                phone: currentPhone,
                otp: otp
            }
        );

        clearInterval(countdownInterval);

        countdownInterval = null;

        resendTimer.textContent = "";

        otpSuccess.textContent =
            "Mobile number verified successfully!";

        verifyOtpButton.textContent = "Redirecting...";

        clearOtpInputs();

        // Redirect based on patient profile status

        if (result.profile_completed) {

            window.location.replace(
                "/patient/dashboard/"
            );

        } else {

            window.location.replace(
                "/patient/register/"
            );

        }

    } catch (error) {

        otpError.textContent = error.message;

        clearOtpInputs();

        otpInputs[0].focus();

        busy = false;

        verifyOtpButton.disabled = false;
        changePhoneButton.disabled = false;

        resendOtpButton.disabled =
            countdownInterval !== null;

        verifyOtpButton.innerHTML =
            'Verify & Continue <i class="fa-solid fa-arrow-right"></i>';

    }

});


// RESEND COUNTDOWN

function startResendTimer() {

    clearInterval(countdownInterval);

    const deadline = Date.now() + 60000;

    resendOtpButton.disabled = true;

    resendTimer.textContent = "Resend in 01:00";

    countdownInterval = setInterval(function () {

        const remaining = Math.max(
            0,
            Math.ceil((deadline - Date.now()) / 1000)
        );

        const minutes = Math.floor(remaining / 60);
        const seconds = remaining % 60;

        resendTimer.textContent =
            "Resend in " +
            String(minutes).padStart(2, "0") +
            ":" +
            String(seconds).padStart(2, "0");

        if (remaining <= 0) {

            clearInterval(countdownInterval);

            countdownInterval = null;

            resendOtpButton.disabled = busy;

            resendTimer.textContent = "";

        }

    }, 1000);

}


// RESEND OTP

resendOtpButton.addEventListener("click", async function () {

    if (busy) return;

    busy = true;

    resendOtpButton.disabled = true;
    verifyOtpButton.disabled = true;
    changePhoneButton.disabled = true;

    otpError.textContent = "";
    otpSuccess.textContent = "";

    try {

        await postRequest(
            "/api/auth/send-otp/",
            {
                phone: currentPhone
            }
        );

        clearOtpInputs();

        otpSuccess.textContent =
            "New verification code generated successfully.";

        startResendTimer();

        otpInputs[0].focus();

    } catch (error) {

        otpError.textContent = error.message;

        resendOtpButton.disabled = false;

    } finally {

        busy = false;

        verifyOtpButton.disabled = false;
        changePhoneButton.disabled = false;

    }

});


// CHANGE MOBILE NUMBER

changePhoneButton.addEventListener("click", function () {

    if (busy) return;

    clearInterval(countdownInterval);

    countdownInterval = null;

    currentPhone = "";

    clearOtpInputs();

    otpError.textContent = "";
    otpSuccess.textContent = "";
    phoneError.textContent = "";

    resendTimer.textContent = "";

    otpSection.hidden = true;
    phoneSection.hidden = false;

    phoneInput.focus();

});
