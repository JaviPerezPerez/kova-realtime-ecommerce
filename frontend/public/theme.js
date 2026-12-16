// Se ejecuta antes del primer pintado para evitar el destello de tema claro.
try {
  var t = localStorage.getItem('kova:theme')
  if (t === 'dark' || (!t && matchMedia('(prefers-color-scheme: dark)').matches)) {
    document.documentElement.classList.add('dark')
  }
} catch (e) {}
