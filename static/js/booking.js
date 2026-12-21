document.addEventListener("DOMContentLoaded", function () {

    const form = document.getElementById("bookingForm");

    const department = document.getElementById("department");
    const doctorList = document.getElementById("doctorList");
    const doctorId = document.getElementById("doctorId");

    const appointmentDate =
        document.getElementById("appointmentDate");

    const slotMessage =
        document.getElementById("slotMessage");

    const slotId =
        document.getElementById("slotId");

    const recommendedSlotCard =
        document.getElementById("recommendedSlotCard");

    const recommendedTime =
        document.getElementById("recommendedTime");

    const selectedSlotCard =
        document.getElementById("selectedSlotCard");

    const selectedTime =
        document.getElementById("selectedTime");

    const recommendedArrival =
        document.getElementById("recommendedArrival");

    const estimatedCompletion =
        document.getElementById("estimatedCompletion");

    const arrivalDetails =
        document.getElementById("arrivalDetails");

    const queueStatus =
        document.getElementById("queueStatus");

    const estimateMessage =
        document.getElementById("estimateMessage");

    const toggleAlternatives =
        document.getElementById("toggleAlternatives");

    const alternativePanel =
        document.getElementById("alternativePanel");

    const confirmButton =
        document.getElementById("confirmButton");

    const bookingError =
        document.getElementById("bookingError");

    const summaryDepartment =
        document.getElementById("summaryDepartment");

    const summaryDoctor =
        document.getElementById("summaryDoctor");

    const summaryMode =
        document.getElementById("summaryMode");

    const summaryDate =
        document.getElementById("summaryDate");

    const summarySlot =
        document.getElementById("summarySlot");

    const summaryAllocation =
        document.getElementById("summaryAllocation");

    const summaryArrival =
        document.getElementById("summaryArrival");

    const summaryArrivalRow =
        document.getElementById("summaryArrivalRow");

    const summaryEstimateType =
        document.getElementById("summaryEstimateType");

    const csrfToken = form.querySelector(
        "[name=csrfmiddlewaretoken]"
    ).value;

    let doctorRequest = 0;
    let slotRequest = 0;
    let submitting = false;


    // ==========================================
    // 1. COMMON FUNCTIONS
    // ==========================================

    function getConsultationMode() {

        return form.querySelector(
            'input[name="consult_type"]:checked'
        ).value;
    }

    function showError(message) {

        bookingError.textContent = message;
        bookingError.hidden = false;
    }

    function clearError() {

        bookingError.textContent = "";
        bookingError.hidden = true;
    }

    function updateConfirmButton() {

        confirmButton.disabled = !(
            department.value &&
            doctorId.value &&
            appointmentDate.value &&
            slotId.value &&
            form.checkValidity() &&
            !submitting
        );
    }

    function updateArrivalVisibility() {

        const isVideo =
            getConsultationMode() === "video";

        arrivalDetails.hidden = isVideo;

        summaryArrivalRow.hidden = isVideo;
    }

    function resetSlots(message) {

        slotRequest++;

        slotId.value = "";

        slotMessage.textContent = message;

        recommendedSlotCard.hidden = true;
        selectedSlotCard.hidden = true;

        if (toggleAlternatives) {

            toggleAlternatives.hidden = true;
        }

        if (alternativePanel) {

            alternativePanel.hidden = true;
        }

        recommendedTime.textContent = "";
        selectedTime.textContent = "";

        recommendedArrival.textContent = "--";

        estimatedCompletion.textContent = "--";

        queueStatus.textContent = "--";

        estimateMessage.textContent =
            "This is a preliminary estimate, " +
            "not a fixed consultation time.";

        summarySlot.textContent = "Pending";

        summaryArrival.textContent = "Pending";

        summaryAllocation.textContent = "Pending";

        summaryEstimateType.textContent = "Preliminary";

        updateArrivalVisibility();

        updateConfirmButton();
    }

    async function readResponse(response) {

        if (response.redirected) {

            throw new Error(
                "Your session may have expired. " +
                "Please log in again."
            );
        }

        const contentType =
            response.headers.get("content-type") || "";

        if (!contentType.includes("application/json")) {

            if (response.status === 403) {

                throw new Error(
                    "Access denied or session expired. " +
                    "Please refresh the page and try again."
                );
            }

            throw new Error(
                "Unable to process the request. " +
                "Please try again."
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
    // 2. LOAD AVAILABLE DOCTORS
    // ==========================================

    async function loadDoctors() {

        const requestId = ++doctorRequest;

        clearError();

        doctorId.value = "";

        doctorList.replaceChildren();

        summaryDoctor.textContent = "Not selected";

        resetSlots(
            "Select a doctor and consultation date."
        );

        summaryDepartment.textContent = department.value
            ? department.options[
                department.selectedIndex
              ].text.trim()
            : "Not selected";

        if (!department.value) {

            doctorList.textContent =
                "Select a department to view available doctors.";

            return;
        }

        doctorList.textContent = "Loading doctors...";

        try {

            const url = new URL(
                form.dataset.doctorsUrl,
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

            if (requestId !== doctorRequest) return;

            doctorList.replaceChildren();

            if (data.doctors.length === 0) {

                doctorList.textContent =
                    "No doctors are currently available.";

                return;
            }

            data.doctors.forEach(function (doctor) {

                const card =
                    document.createElement("button");

                card.type = "button";

                card.className = "doctor-card";

                card.setAttribute(
                    "aria-pressed",
                    "false"
                );

                card.innerHTML = `
                    <div class="doctor-icon">
                        <i class="fa-solid fa-user-doctor"></i>
                    </div>

                    <div class="doctor-details">
                        <h3></h3>
                        <p></p>
                        <small></small>
                    </div>

                    <i class="fa-solid fa-circle-check doctor-check"></i>
                `;

                card.querySelector("h3").textContent =
                    "Dr. " + doctor.name;

                card.querySelector("p").textContent =
                    doctor.specialization + " | " +
                    doctor.qualification;

                card.querySelector("small").textContent =
                    doctor.experience + " years experience | " +
                    doctor.duration + " min consultation";

                card.addEventListener("click", function () {

                    if (submitting) return;

                    doctorList.querySelectorAll(".doctor-card")
                        .forEach(function (item) {

                            item.classList.remove("selected");

                            item.setAttribute(
                                "aria-pressed",
                                "false"
                            );
                        });

                    card.classList.add("selected");

                    card.setAttribute(
                        "aria-pressed",
                        "true"
                    );

                    doctorId.value = doctor.id;

                    summaryDoctor.textContent =
                        "Dr. " + doctor.name;

                    clearError();

                    loadSlots();
                });

                doctorList.appendChild(card);
            });

        } catch (error) {

            if (requestId !== doctorRequest) return;

            doctorList.textContent = error.message;
        }
    }


    // ==========================================
    // 3. DISPLAY INITIAL TOKEN ESTIMATES
    // ==========================================

    function allocateSlot(slot) {

        // Internal service position ID

        slotId.value = slot.id;

        const consultationTime =
            slot.estimated_consultation ||
            slot.start_time;

        const completionTime =
            slot.estimated_completion ||
            slot.end_time;

        const arrivalTime =
            slot.recommended_arrival || "--";

        // Display initial estimated consultation

        recommendedTime.textContent =
            consultationTime;

        recommendedArrival.textContent =
            arrivalTime;

        estimatedCompletion.textContent =
            completionTime;

        queueStatus.textContent =
            slot.queue_status_label ||
            "Live tracking unavailable";

        estimateMessage.textContent =
            slot.estimate_message ||
            "This is a preliminary estimate. " +
            "Actual consultation timing may change.";

        recommendedSlotCard.hidden = false;

        // Avoid displaying the same estimate twice

        selectedTime.textContent =
            consultationTime;

        selectedSlotCard.hidden = true;

        // Update booking summary

        summarySlot.textContent =
            consultationTime;

        summaryArrival.textContent =
            arrivalTime;

        summaryAllocation.textContent =
            "Automatically Recommended";

        summaryEstimateType.textContent =
            slot.estimate_type === "historical"
                ? "Historical"
                : "Preliminary";

        updateArrivalVisibility();

        updateConfirmButton();
    }


    // ==========================================
    // 4. FIND COMPATIBLE TOKEN POSITION
    // ==========================================

    async function loadSlots() {

        resetSlots(
            "Select a doctor and consultation date."
        );

        const requestId = slotRequest;

        if (!doctorId.value || !appointmentDate.value) {

            return;
        }

        if (!appointmentDate.checkValidity()) {

            slotMessage.textContent =
                "Please select a valid consultation date.";

            return;
        }

        slotMessage.textContent =
            "Checking token availability and calculating estimates...";

        const data = new URLSearchParams();

        data.append(
            "doctor_id",
            doctorId.value
        );

        data.append(
            "date",
            appointmentDate.value
        );

        data.append(
            "consult_type",
            getConsultationMode()
        );

        try {

            const response = await fetch(
                form.dataset.slotsUrl,
                {

                    method: "POST",

                    credentials: "same-origin",

                    headers: {

                        "X-CSRFToken": csrfToken,

                        "Content-Type":
                            "application/x-www-form-urlencoded"
                    },

                    body: data
                }
            );

            const result = await readResponse(response);

            // Ignore outdated responses

            if (requestId !== slotRequest) return;

            if (!result.recommended_slot) {

                slotMessage.textContent =
                    result.message ||
                    "No compatible tokens are available. " +
                    "Please select another doctor or date.";

                return;
            }

            // Display the recommended estimate

            allocateSlot(result.recommended_slot);

            slotMessage.textContent =
                "Token availability confirmed. " +
                "Review your initial estimate before booking.";

        } catch (error) {

            if (requestId !== slotRequest) return;

            slotMessage.textContent = error.message;

            updateConfirmButton();
        }
    }


    // ==========================================
    // 5. DEPARTMENT CHANGE
    // ==========================================

    department.addEventListener(
        "change",
        loadDoctors
    );


    // ==========================================
    // 6. CONSULTATION DATE CHANGE
    // ==========================================

    appointmentDate.addEventListener(
        "change",
        function () {

            clearError();

            if (appointmentDate.value) {

                const date = new Date(
                    appointmentDate.value + "T00:00:00"
                );

                summaryDate.textContent =
                    date.toLocaleDateString("en-IN", {

                        day: "2-digit",

                        month: "short",

                        year: "numeric"
                    });

            } else {

                summaryDate.textContent =
                    "Not selected";
            }

            loadSlots();
        }
    );


    // ==========================================
    // 7. CONSULTATION MODE CHANGE
    // ==========================================

    form.querySelectorAll(
        'input[name="consult_type"]'
    ).forEach(function (radio) {

        radio.addEventListener(
            "change",
            function () {

                summaryMode.textContent =
                    getConsultationMode() === "video"
                        ? "Video Consultation"
                        : "In-person";

                clearError();

                updateArrivalVisibility();

                loadSlots();
            }
        );
    });


    // ==========================================
    // 8. CONFIRM AND GENERATE DIGITAL TOKEN
    // ==========================================

    form.addEventListener(
        "submit",
        async function (event) {

            event.preventDefault();

            if (submitting) return;

            clearError();

            if (
                !department.value ||
                !doctorId.value ||
                !appointmentDate.value ||
                !slotId.value ||
                !form.checkValidity()
            ) {

                showError(
                    "Complete all required booking details."
                );

                return;
            }

            const bookingData = new FormData(form);

            submitting = true;

            const controls = Array.from(
                form.querySelectorAll(
                    "select, input, textarea, button"
                )
            );

            const previousStates = controls.map(
                control => control.disabled
            );

            controls.forEach(
                control => control.disabled = true
            );

            confirmButton.textContent =
                "Generating digital token...";

            let booked = false;

            try {

                const response = await fetch(
                    form.dataset.confirmUrl,
                    {

                        method: "POST",

                        credentials: "same-origin",

                        headers: {

                            "X-CSRFToken": csrfToken
                        },

                        body: bookingData
                    }
                );

                const result = await readResponse(response);

                booked = true;

                confirmButton.textContent =
                    "Token generated successfully!";

                window.location.href =
                    result.redirect_url;

            } catch (error) {

                showError(
                    error.message +
                    " Please review the updated token estimate " +
                    "before confirming again."
                );

            } finally {

                if (!booked) {

                    submitting = false;

                    controls.forEach(
                        function (control, index) {

                            control.disabled =
                                previousStates[index];
                        }
                    );

                    confirmButton.innerHTML = `
                        <i class="fa-solid fa-ticket"></i>
                        Confirm &amp; Generate Token
                    `;

                    loadSlots();

                    updateConfirmButton();
                }
            }
        }
    );


    // ==========================================
    // 9. INITIAL PAGE STATE
    // ==========================================

    if (toggleAlternatives) {

        toggleAlternatives.hidden = true;
    }

    if (alternativePanel) {

        alternativePanel.hidden = true;
    }

    updateArrivalVisibility();

    updateConfirmButton();

    if (department.value) {

        loadDoctors();
    }

});