
// SHOPMATE SIDEBAR TOGGLE

document.addEventListener("DOMContentLoaded", function () {

    const toggleButton = document.getElementById("sidebarToggle");
    const sidebar = document.querySelector(".sidebar");

    if (toggleButton && sidebar) {

        // Close sidebar when website opens
        sidebar.classList.add("closed");
        document.body.classList.add("sidebar-collapsed");

        // Open and close sidebar
        toggleButton.addEventListener("click", function () {

            sidebar.classList.toggle("closed");
            document.body.classList.toggle("sidebar-collapsed");

        });

    }

});
