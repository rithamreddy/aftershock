/* AFTERSHOCK app.js — Core utilities shared by app.html and app-search.js */

const API = "http://localhost:8000/api";

const $ = (id) => document.getElementById(id);

const toast = (msg, ms = 2500, isError = false) => {
  const t = $("toast");
  if (!t) return;
  t.textContent = msg;
  t.className = "toast" + (isError ? " error" : "") + " show";
  setTimeout(() => t.classList.remove("show"), ms);
};

const app = {
  API,
  $,
  toast,
};

window.app = app;
window.$ = $;
