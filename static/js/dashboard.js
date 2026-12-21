
const sidebar = document.getElementById("sidebar");
const menuToggle = document.getElementById("menuToggle");
const sidebarOverlay = document.getElementById("sidebarOverlay");

const profileButton = document.getElementById("profileButton");
const profileDialog = document.getElementById("profileDialog");

const featureDialog = document.getElementById("featureDialog");
const featureTitle = document.getElementById("featureTitle");


// ==========================================
// MOBILE SIDEBAR
// ==========================================

function openSidebar() {

    sidebar.classList.add("open");

    sidebarOverlay.hidden = false;

    menuToggle.setAttribute(
        "aria-expanded",
        "true"
    );

}

function closeSidebar() {

    sidebar.classList.remove("open");

    sidebarOverlay.hidden = true;

    menuToggle.setAttribute(
        "aria-expanded",
        "false"
    );

}

menuToggle.addEventListener("click", function () {

    if (sidebar.classList.contains("open")) {

        closeSidebar();

    } else {

        openSidebar();

    }

});

sidebarOverlay.addEventListener(
    "click",
    closeSidebar
);

window.addEventListener("resize", function () {

    if (window.innerWidth > 900) {

        closeSidebar();

    }

});

document.addEventListener("keydown", function (event) {

    if (event.key === "Escape") {

        closeSidebar();

    }

});


// ==========================================
// PATIENT PROFILE
// ==========================================

profileButton.addEventListener("click", function () {

    closeSidebar();

    profileDialog.showModal();

});


// ==========================================
// UPCOMING FEATURES
// ==========================================

document.querySelectorAll("[data-feature]").forEach(button => {

    button.addEventListener("click", function () {

        const feature = this.dataset.feature;

        closeSidebar();

        featureTitle.textContent = feature;

        featureDialog.showModal();

    });

});


// ==========================================
// CLOSE DIALOGS
// ==========================================

document.querySelectorAll("[data-close]").forEach(button => {

    button.addEventListener("click", function () {

        const dialog = document.getElementById(
            this.dataset.close
        );

        if (dialog) {

            dialog.close();

        }

    });

});
