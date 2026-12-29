// ironrule site — install-command copy + verdict stamp entrance.

const toast = document.createElement("div");
toast.className = "toast";
toast.setAttribute("role", "status");
document.body.appendChild(toast);
let toastTimer;

function showToast(msg) {
  toast.textContent = msg;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 1800);
}

document.querySelectorAll("[data-copy]").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const cmd = btn.getAttribute("data-copy");
    try {
      await navigator.clipboard.writeText(cmd);
      showToast("copied: " + cmd);
    } catch {
      showToast(cmd);
    }
  });
});

const stamp = document.getElementById("verdict-stamp");
if (stamp && "IntersectionObserver" in window) {
  const io = new IntersectionObserver(
    (entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) {
          stamp.classList.add("slam");
          io.disconnect();
        }
      });
    },
    { threshold: 0.6 }
  );
  io.observe(stamp);
} else if (stamp) {
  stamp.classList.add("slam");
}
