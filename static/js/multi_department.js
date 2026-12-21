document.addEventListener("DOMContentLoaded", function () {

    // ==========================================
    // 1. GET HTML ELEMENTS
    // ==========================================

    const form = document.getElementById("multiBookingForm");

    if (!form) return;

    const department1 = document.getElementById("department1");
    const department2 = document.getElementById("department2");

    const doctor1 = document.getElementById("doctor1");
    const doctor2 = document.getElementById("doctor2");

    const appointmentDate =
        document.getElementById("appointmentDate");

    const generateButton =
        document.getElementById("generatePlanButton");

    const confirmButton =
        document.getElementById("confirmPlanButton");

    const changeButton =
        document.getElementById("changePlanButton");

    const bookingError =
        document.getElementById("bookingError");

    const emptyPlan =
        document.getElementById("emptyPlan");

    const planResult =
        document.getElementById("planResult");

    const arrivalRow =
        document.getElementById("arrivalRow");

    const doctorsUrl = form.dataset.doctorsUrl;
    const planUrl = form.dataset.planUrl;
    const confirmUrl = form.dataset.confirmUrl;

    const csrfToken = form.querySelector(
        "[name=csrfmiddlewaretoken]"
    ).value;

    let planGenerated = false;
    let isBusy = false;

    let doctorRequest1 = 0;
    let doctorRequest2 = 0;


    // ==========================================
    // 2. ERROR HANDLING
    // ==========================================

    function showError(message) {

        bookingError.textContent = message;

        bookingError.hidden = false;

        bookingError.scrollIntoView({
            behavior: "smooth",
            block: "nearest"
        });
    }

    function clearError() {

        bookingError.textContent = "";

        bookingError.hidden = true;
    }


    // ==========================================
    // 3. RESET GENERATED PLAN
    // ==========================================

    function resetPlan() {

        planGenerated = false;

        emptyPlan.hidden = false;

        planResult.hidden = true;

        confirmButton.disabled = true;
    }


    // ==========================================
    // 4. READ SERVER RESPONSE
    // ==========================================

    async function readResponse(response) {

        const contentType = response.headers.get(
            "content-type"
        ) || "";

        if (response.redirected || response.status === 403) {

            throw new Error(
                "Session expired or access denied. " +
                "Please refresh the page and try again."
            );
        }

        if (!contentType.includes("application/json")) {

            throw new Error(
                "Unexpected server response. Please try again."
            );
        }

        const data = await response.json();

        if (!response.ok || !data.success) {

            throw new Error(
                data.message || "Something went wrong."
            );
        }

        return data;
    }


    // ==========================================
    // 5. PREVENT SAME DEPARTMENT SELECTION
    // ==========================================

    function updateDepartmentOptions() {

        Array.from(department1.options).forEach(option => {

            option.disabled = (
                option.value !== "" &&
                option.value === department2.value
            );
        });

        Array.from(department2.options).forEach(option => {

            option.disabled = (
                option.value !== "" &&
                option.value === department1.value
            );
        });
    }


    // ==========================================
    // 6. LOAD AVAILABLE DOCTORS
    // ==========================================

    async function loadDoctors(
        department,
        doctorSelect,
        number
    ) {

        const requestId = number === 1
            ? ++doctorRequest1
            : ++doctorRequest2;

        function isLatestRequest() {

            return number === 1
                ? requestId === doctorRequest1
                : requestId === doctorRequest2;
        }

        doctorSelect.replaceChildren();

        doctorSelect.disabled = true;

        if (!department.value) {

            doctorSelect.add(
                new Option("Select department first", "")
            );

            return;
        }

        doctorSelect.add(
            new Option("Loading doctors...", "")
        );

        try {

            const url = new URL(
                doctorsUrl,
                window.location.origin
            );

            url.searchParams.set(
                "department_id",
                department.value
            );

            const response = await fetch(url, {

                credentials: "same-origin"
            });

            const data = await readResponse(response);

            if (!isLatestRequest()) return;

            doctorSelect.replaceChildren();

            const doctors = data.doctors || [];

            if (doctors.length === 0) {

                doctorSelect.add(
                    new Option("No doctors available", "")
                );

                showError(
                    "No available doctors in the selected department."
                );

                return;
            }

            doctorSelect.add(
                new Option("Select doctor", "")
            );

            doctors.forEach(doctor => {

                const specialization = doctor.specialization
                    ? " - " + doctor.specialization
                    : "";

                doctorSelect.add(
                    new Option(
                        doctor.name + specialization,
                        doctor.id
                    )
                );
            });

            doctorSelect.disabled = false;

        } catch (error) {

            if (!isLatestRequest()) return;

            doctorSelect.replaceChildren();

            doctorSelect.add(
                new Option("Unable to load doctors", "")
            );

            showError(error.message);
        }
    }


    // ==========================================
    // 7. DEPARTMENT CHANGE EVENTS
    // ==========================================

    department1.addEventListener("change", function () {

        clearError();

        resetPlan();

        updateDepartmentOptions();

        loadDoctors(department1, doctor1, 1);
    });

    department2.addEventListener("change", function () {

        clearError();

        resetPlan();

        updateDepartmentOptions();

        loadDoctors(department2, doctor2, 2);
    });


    // ==========================================
    // 8. RESET PLAN WHEN INPUTS CHANGE
    // ==========================================

    doctor1.addEventListener("change", function () {

        clearError();

        resetPlan();
    });

    doctor2.addEventListener("change", function () {

        clearError();

        resetPlan();
    });

    appointmentDate.addEventListener("change", function () {

        clearError();

        resetPlan();
    });

    form.querySelectorAll(
        'input[type="radio"]'
    ).forEach(radio => {

        radio.addEventListener("change", function () {

            clearError();

            resetPlan();
        });
    });


    // ==========================================
    // 9. VALIDATE BOOKING FORM
    // ==========================================

    function validateForm() {

        if (!department1.value || !department2.value) {

            showError("Please select both departments.");

            return false;
        }

        if (department1.value === department2.value) {

            showError(
                "Please select two different departments."
            );

            return false;
        }

        if (!doctor1.value || !doctor2.value) {

            showError("Please select both doctors.");

            return false;
        }

        if (!appointmentDate.value) {

            showError("Please select a consultation date.");

            return false;
        }

        if (
            appointmentDate.min &&
            appointmentDate.value < appointmentDate.min
        ) {

            showError(
                "Cannot book tokens in the past."
            );

            return false;
        }

        if (!form.reportValidity()) {

            return false;
        }

        return true;
    }


    // ==========================================
    // 10. DISPLAY HELPERS
    // ==========================================

    function formatMode(mode) {

        return mode === "video"
            ? "Virtual Consultation"
            : "In Person";
    }

    function setText(id, value) {

        const element = document.getElementById(id);

        if (element) {

            element.textContent = value ?? "--";
        }
    }


    // ==========================================
    // 11. DISPLAY SYNCHRONIZED TOKEN PLAN
    // ==========================================

    function displayPlan(data) {

        const first = data.first_appointment;

        const second = data.second_appointment;

        setText("planDate", data.date);


        // --------------------------------------
        // FIRST CONSULTATION
        // --------------------------------------

        setText(
            "firstDepartment",
            first.department
        );

        setText(
            "firstDoctor",
            first.doctor
        );

        setText(
            "firstTime",
            first.estimated_consultation ||
            first.start_time
        );

        setText(
            "firstCompletion",
            first.estimated_completion ||
            first.end_time
        );

        setText(
            "firstMode",
            formatMode(first.mode)
        );


        // --------------------------------------
        // SECOND CONSULTATION
        // --------------------------------------

        setText(
            "secondDepartment",
            second.department
        );

        setText(
            "secondDoctor",
            second.doctor
        );

        setText(
            "secondTime",
            second.estimated_consultation ||
            second.start_time
        );

        setText(
            "secondCompletion",
            second.estimated_completion ||
            second.end_time
        );

        setText(
            "secondMode",
            formatMode(second.mode)
        );


        // --------------------------------------
        // ESTIMATED TRANSITION GAP
        // --------------------------------------

        let gapText =
            data.gap_minutes + "-minute estimated gap";

        if (data.transition_buffer_minutes > 0) {

            gapText += " (includes " +
                data.transition_buffer_minutes +
                "-minute transition buffer)";
        }

        setText("gapTime", gapText);


        // --------------------------------------
        // RECOMMENDED HOSPITAL ARRIVAL
        // --------------------------------------

        const hasPhysicalConsultation =
            data.has_physical_consultation ??
            (
                first.mode === "in_person" ||
                second.mode === "in_person"
            );

        arrivalRow.hidden = !hasPhysicalConsultation;

        setText(
            "arrivalTime",
            data.recommended_arrival ||
            "Not available"
        );


        // --------------------------------------
        // CONSULTATION STATISTICS
        // --------------------------------------

        setText(
            "completionTime",
            data.estimated_completion
        );

        setText(
            "waitingGap",
            data.gap_minutes + " minutes"
        );

        setText(
            "totalDuration",
            data.total_duration_minutes + " minutes"
        );


        // --------------------------------------
        // ESTIMATION TYPE AND QUEUE STATUS
        // --------------------------------------

        setText(
            "estimateType",
            data.estimate_type === "historical"
                ? "Historical"
                : "Preliminary"
        );

        setText(
            "queueStatus",
            data.queue_status_label ||
            "Live tracking unavailable"
        );

        setText(
            "estimateMessage",
            data.estimate_message ||
            "These are preliminary estimates, " +
            "not fixed consultation timings."
        );


        // --------------------------------------
        // SHOW GENERATED PLAN
        // --------------------------------------

        emptyPlan.hidden = true;

        planResult.hidden = false;

        planGenerated = true;

        confirmButton.disabled = isBusy;

        if (window.innerWidth <= 760) {

            planResult.scrollIntoView({

                behavior: "smooth",

                block: "start"
            });
        }
    }


    // ==========================================
    // 12. DISABLE FORM DURING REQUEST
    // ==========================================

    let previousDisabledStates = new Map();

    function setBusy(busy) {

        isBusy = busy;

        const controls = form.querySelectorAll(
            "input, select, textarea, button"
        );

        if (busy) {

            previousDisabledStates.clear();

            controls.forEach(control => {

                previousDisabledStates.set(
                    control,
                    control.disabled
                );

                control.disabled = true;
            });

        } else {

            controls.forEach(control => {

                control.disabled =
                    previousDisabledStates.get(control) || false;
            });

            previousDisabledStates.clear();
        }

        confirmButton.disabled = busy || !planGenerated;

        changeButton.disabled = busy;
    }


    // ==========================================
    // 13. GENERATE SMART TOKEN PLAN
    // ==========================================

    form.addEventListener("submit", async function (event) {

        event.preventDefault();

        if (isBusy) return;

        clearError();

        if (!validateForm()) return;

        resetPlan();

        const formData = new FormData(form);

        const originalText = generateButton.innerHTML;

        setBusy(true);

        generateButton.innerHTML =
            '<i class="fa-solid fa-spinner fa-spin"></i> ' +
            'Generating Token Plan...';

        try {

            const response = await fetch(planUrl, {

                method: "POST",

                credentials: "same-origin",

                headers: {

                    "X-CSRFToken": csrfToken
                },

                body: formData
            });

            const data = await readResponse(response);

            displayPlan(data);

        } catch (error) {

            resetPlan();

            showError(error.message);

        } finally {

            setBusy(false);

            generateButton.innerHTML = originalText;
        }
    });


    // ==========================================
    // 14. CONFIRM AND GENERATE BOTH TOKENS
    // ==========================================

    confirmButton.addEventListener("click", async function () {

        if (isBusy || !planGenerated) return;

        clearError();

        if (!validateForm()) return;

        const formData = new FormData(form);

        const originalText = confirmButton.innerHTML;

        let bookingSuccessful = false;

        setBusy(true);

        confirmButton.innerHTML =
            '<i class="fa-solid fa-spinner fa-spin"></i> ' +
            'Generating Both Tokens...';

        try {

            const response = await fetch(confirmUrl, {

                method: "POST",

                credentials: "same-origin",

                headers: {

                    "X-CSRFToken": csrfToken
                },

                body: formData
            });

            const data = await readResponse(response);

            if (data.redirect_url) {

                bookingSuccessful = true;

                confirmButton.textContent =
                    "Both tokens generated successfully!";

                window.location.href = data.redirect_url;

            } else {

                throw new Error(
                    "Booking response could not be verified. " +
                    "Please check your dashboard before booking again."
                );
            }

        } catch (error) {

            resetPlan();

            showError(
                error.message +
                " Check your dashboard if the booking status is uncertain."
            );

        } finally {

            if (!bookingSuccessful) {

                setBusy(false);

                confirmButton.innerHTML = originalText;
            }
        }
    });


    // ==========================================
    // 15. CHANGE BOOKING DETAILS
    // ==========================================

    changeButton.addEventListener("click", function () {

        if (isBusy) return;

        clearError();

        resetPlan();

        department1.scrollIntoView({

            behavior: "smooth",

            block: "center"
        });

        department1.focus({

            preventScroll: true
        });
    });


    // ==========================================
    // 16. INITIAL PAGE STATE
    // ==========================================

    resetPlan();

    clearError();

    updateDepartmentOptions();

    if (department1.value) {

        loadDoctors(department1, doctor1, 1);
    }

    if (department2.value) {

        loadDoctors(department2, doctor2, 2);
    }

});