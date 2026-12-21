
const sidebar = document.getElementById("sidebar");

const menuToggle = document.getElementById(
    "menuToggle"
);

const sidebarOverlay = document.getElementById(
    "sidebarOverlay"
);

const featureDialog = document.getElementById(
    "featureDialog"
);

const featureTitle = document.getElementById(
    "featureTitle"
);

const closeDialog = document.getElementById(
    "closeDialog"
);


// OPEN MOBILE SIDEBAR

function openSidebar() {

    sidebar.classList.add("open");

    sidebarOverlay.hidden = false;

    menuToggle.setAttribute(
        "aria-expanded", "true"
    );

}


// CLOSE MOBILE SIDEBAR

function closeSidebar() {

    sidebar.classList.remove("open");

    sidebarOverlay.hidden = true;

    menuToggle.setAttribute(
        "aria-expanded", "false"
    );

}


// TOGGLE SIDEBAR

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


// RESPONSIVE SIDEBAR

window.addEventListener("resize", function () {

    if (window.innerWidth > 900) {

        closeSidebar();

    }

});


// TEMPORARY FEATURE DIALOG

document.querySelectorAll("[data-feature]")
    .forEach(function (button) {

        button.addEventListener("click", function () {

            const feature = this.dataset.feature;

            closeSidebar();

            featureTitle.textContent = feature;

            featureDialog.showModal();

        });

    });


// CLOSE DIALOG

closeDialog.addEventListener("click", function () {

    featureDialog.close();

});


// ESCAPE KEY

document.addEventListener("keydown", function (event) {

    if (event.key === "Escape") {

        closeSidebar();

    }

});
