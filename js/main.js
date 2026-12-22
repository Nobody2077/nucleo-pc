/* ============================================================
   NÚCLEO · la torre que se desarma con el scroll
   Idea (receta freight-scroll-hero de MotionSites, adaptada):
   - Una pista alta (.recorrido) con un escenario sticky.
   - El progreso del scroll elige UN fotograma de los 150 renders de Blender
     y se dibuja en un <canvas> (más fiable que adelantar un <video>).
   - La pista está dividida en tramos: intro, 8 piezas y cierre.
   ============================================================ */
(() => {
  const TOTAL = 150;
  const reducir = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Fotograma donde cada pieza termina de salir (de la coreografía de animar_torre.py).
  // El índice 0 es el inicio del despiece (el vidrio empieza a salir en el 12).
  const CLAVE = [12, 34, 50, 64, 74, 86, 92, 108, 120];

  // Dónde está cada pieza en la imagen (0-1), medido en Blender con posiciones.py,
  // y hacia qué lado sale la línea de cota para no tapar otras piezas.
  const ANCLAS = [
    null,
    { x: 0.42, y: 0.20, lado: 'izq', nombre: 'Gabinete' },
    { x: 0.93, y: 0.36, lado: 'arriba', nombre: 'Ventiladores' },
    { x: 0.22, y: 0.62, lado: 'abajo', nombre: 'Tarjeta gráfica' },
    { x: 0.455, y: 0.17, lado: 'arriba', nombre: 'Memoria RAM' },
    { x: 0.29, y: 0.30, lado: 'izq', nombre: 'Procesador' },
    { x: 0.455, y: 0.436, lado: 'izq', nombre: 'Disco M.2' },
    { x: 0.34, y: 0.81, lado: 'izq', nombre: 'Fuente' },
    { x: 0.50, y: 0.50, lado: 'abajo', nombre: 'Placa madre' },
  ];

  // Tramos de la pista: 1 de intro + 8 piezas + 1.2 de cierre.
  const TRAMOS = 1 + 8 + 1.2;
  const ASENTAR = 0.7;   // la pieza termina de moverse al 70% de su tramo; el resto es pausa para leer

  const recorrido = document.querySelector('.recorrido');
  const escenario = document.querySelector('.escenario');
  const lienzo = document.querySelector('.lienzo');
  const ctx = lienzo.getContext('2d');
  const paneles = [...document.querySelectorAll('.panel')];
  const linea = document.querySelector('.cota-linea');
  const punto = document.querySelector('.cota-punto');
  const etiqueta = document.querySelector('.cota-etq');
  const lPieza = document.querySelector('.l-pieza');
  const lFrame = document.querySelector('.l-frame');
  const lectura = document.querySelector('.lectura');

  // ---------- 1. Altura de la pista ----------
  // Cada tramo mide ~75% de la pantalla (65% en celular): suficiente para leer sin cansar el dedo.
  function medirPista() {
    const porTramo = window.innerWidth < 900 ? 0.65 : 0.75;
    recorrido.style.height = `${Math.round((TRAMOS * porTramo + 1) * window.innerHeight)}px`;
  }
  medirPista();

  // ---------- 2. Carga de fotogramas ----------
  // En celular se bajan los de 720 px (3,3 MB en total); en escritorio los de 1200 px.
  const carpeta = (escenario.clientWidth * Math.min(window.devicePixelRatio || 1, 2)) > 820 ? 'desktop' : 'movil';
  const blobs = new Array(TOTAL + 1);  // los 150 WebP comprimidos (pesan poco)
  const mapas = new Map();             // fotograma → imagen YA descomprimida, lista para dibujar
  let cargados = 0;

  // Orden de carga "progresivo": primero 1 de cada 16, luego 1 de cada 8, 4, 2 y 1.
  // Así, aunque la conexión sea lenta, el scroll ya muestra la torre a saltos y se va afinando.
  const orden = [];
  const vistos = new Set();
  for (const paso of [16, 8, 4, 2, 1]) {
    for (let f = 1; f <= TOTAL; f += paso) if (!vistos.has(f)) { vistos.add(f); orden.push(f); }
  }
  if (!vistos.has(TOTAL)) orden.splice(1, 0, TOTAL);

  async function cargar(f) {
    try {
      const r = await fetch(`frames/${carpeta}/f_${String(f).padStart(3, '0')}.webp`);
      if (r.ok) blobs[f] = await r.blob();
    } catch { /* si uno falla, se dibuja el vecino */ }
    cargados++;
    actualizarLectura();
    preparar();
  }

  // Descomprimir un WebP tarda ~18 ms en un celular modesto: más que un cuadro a 60 fps (16 ms).
  // Por eso se hace ANTES y fuera del hilo principal (createImageBitmap), no al momento de dibujar.
  // Tener los 150 abiertos gastaría más de 300 MB, así que solo se guardan:
  //   - una "ventana" alrededor del fotograma actual, y
  //   - 1 de cada 10 fijo, para que un scroll muy rápido siempre tenga algo cerca que mostrar.
  const VENTANA = 14, BASE = 10, A_LA_VEZ = 4;
  const enCurso = new Set();
  const esBase = (f) => f === 1 || f % BASE === 0;
  const hace_falta = (f) => esBase(f) || Math.abs(f - fotograma) <= VENTANA;

  async function descomprimir(blob) {
    if (window.createImageBitmap) return createImageBitmap(blob);
    const img = new Image();                       // navegadores viejos
    img.src = URL.createObjectURL(blob);
    try { await img.decode(); } finally { URL.revokeObjectURL(img.src); }
    return img;
  }

  function siguiente() {
    const listo = (f) => f < 1 || f > TOTAL || !blobs[f] || mapas.has(f) || enCurso.has(f);
    for (let d = 0; d <= VENTANA; d++) {           // primero lo más cercano a lo que se ve
      if (!listo(fotograma + d)) return fotograma + d;
      if (!listo(fotograma - d)) return fotograma - d;
    }
    for (let f = 1; f <= TOTAL; f++) if (esBase(f) && !listo(f)) return f;
    return 0;
  }

  function preparar() {
    for (const [f, m] of mapas) if (!hace_falta(f)) { m.close?.(); mapas.delete(f); }   // liberar memoria
    let f;
    while (enCurso.size < A_LA_VEZ && (f = siguiente())) {
      const n = f;
      enCurso.add(n);
      descomprimir(blobs[n])
        .then((m) => { mapas.set(n, m); pedirDibujo(); })
        .catch(() => { blobs[n] = null; })
        .finally(() => { enCurso.delete(n); preparar(); });
    }
  }
  // 6 descargas a la vez: el navegador no se ahoga y la primera imagen llega rápido.
  (async () => {
    let i = 0;
    const trabajador = async () => { while (i < orden.length) await cargar(orden[i++]); };
    await Promise.all(Array.from({ length: 6 }, trabajador));
  })();

  // Si el fotograma pedido todavía no llegó, se usa el más cercano que sí esté.
  function cercano(f) {
    for (let d = 0; d < TOTAL; d++) {
      if (mapas.has(f - d)) return f - d;
      if (mapas.has(f + d)) return f + d;
    }
    return 0;
  }

  // ---------- 3. Canvas nítido ----------
  function ajustarLienzo() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const lado = Math.round(escenario.clientWidth * dpr);
    if (lienzo.width !== lado) { lienzo.width = lado; lienzo.height = lado; }
    dibujado = -1;
    pedirDibujo();
  }

  let fotograma = 1, dibujado = -1, pendiente = false;
  function pedirDibujo() {
    if (pendiente) return;
    pendiente = true;
    requestAnimationFrame(() => {
      pendiente = false;
      const f = cercano(fotograma);
      if (!f || f === dibujado) return;
      ctx.clearRect(0, 0, lienzo.width, lienzo.height);
      ctx.drawImage(mapas.get(f), 0, 0, lienzo.width, lienzo.height);
      dibujado = f;
    });
  }

  // ---------- 4. Scroll → tramo → fotograma ----------
  const suave = (t) => t;   // el fotograma va lineal: el render ya trae su propio ease-out (QUART)
  function fotogramaDe(u) {
    if (u < 1) {                                     // intro: quieta la primera mitad, luego empieza a abrirse
      const t = Math.max(0, (u - 0.5) / 0.5);
      return reducir ? 1 : 1 + (CLAVE[0] - 1) * suave(t);
    }
    if (u < 9) {                                     // pieza k
      const k = Math.floor(u), t = Math.min(1, (u - k) / ASENTAR);
      return reducir ? CLAVE[k] : CLAVE[k - 1] + (CLAVE[k] - CLAVE[k - 1]) * suave(t);
    }
    const t = Math.min(1, (u - 9) / 0.6);            // cierre: termina de abrirse y se queda
    return reducir ? TOTAL : CLAVE[8] + (TOTAL - CLAVE[8]) * suave(t);
  }

  let activo = -1, conCota = false, uActual = 0;
  function aplicar(progreso) {
    const u = Math.min(progreso * TRAMOS, TRAMOS - 0.0001);
    uActual = u;
    const f = Math.max(1, Math.min(TOTAL, Math.round(fotogramaDe(u))));
    if (f !== fotograma) { fotograma = f; preparar(); pedirDibujo(); }

    // Panel activo: cambia por estado (no por scrub), así el texto entra con su ease-out completo.
    const p = Math.min(9, Math.floor(u));
    if (p !== activo) {
      paneles.forEach((el, i) => {
        const si = i === p;
        el.classList.toggle('activo', si);
        el.inert = !si;                      // los botones de paneles ocultos no reciben foco
      });
      activo = p;
      colocarCota(p);
    }
    // La cota aparece cuando la pieza ya se asentó (pausa de lectura).
    const quiere = p >= 1 && p <= 8 && (u - p) >= ASENTAR - 0.02;
    if (quiere !== conCota) { conCota = quiere; escenario.classList.toggle('con-cota', quiere); }
    actualizarLectura();
  }

  // ---------- 5. Cota ámbar ----------
  function colocarCota(p) {
    const a = ANCLAS[p];
    if (!a) return;
    const W = escenario.clientWidth, H = escenario.clientHeight;
    const ax = a.x * W, ay = a.y * H;
    const m = Math.max(16, W * 0.05);           // margen al borde de la placa
    let bx = ax, by = ay;
    if (a.lado === 'izq') bx = m;
    if (a.lado === 'der') bx = W - m;
    if (a.lado === 'arriba') by = Math.max(m + 18, H * 0.07);
    if (a.lado === 'abajo') by = H * (W < 420 ? 0.76 : 0.83);   // por encima de la lectura del escenario
    linea.setAttribute('x1', ax); linea.setAttribute('y1', ay);
    linea.setAttribute('x2', bx); linea.setAttribute('y2', by);
    // La línea se "dibuja" desde la pieza hacia el texto: dasharray = largo, offset de largo → 0.
    linea.style.setProperty('--largo', Math.hypot(bx - ax, by - ay).toFixed(1));
    punto.setAttribute('cx', ax); punto.setAttribute('cy', ay);
    etiqueta.textContent = a.nombre;
    // La etiqueta se apoya en el extremo libre de la línea, del lado de afuera.
    const ew = etiqueta.offsetWidth;
    let ex, ey;
    if (a.lado === 'izq') { ex = bx; ey = by - 22; }
    else if (a.lado === 'der') { ex = bx - ew; ey = by - 22; }
    else if (a.lado === 'arriba') { ex = Math.min(Math.max(bx - ew / 2, m), W - m - ew); ey = by - 22; }
    else { ex = Math.min(Math.max(bx - ew / 2, m), W - m - ew); ey = by + 8; }
    etiqueta.style.transform = `translate(${Math.round(ex)}px, ${Math.round(ey)}px)`;
  }

  // ---------- 6. Lectura tipo instrumento ----------
  let ultimaLectura = '';
  function actualizarLectura() {
    let txt;
    if (cargados < TOTAL) {
      txt = `CARGANDO <b>${String(cargados).padStart(3, '0')}</b> / 150`;
    } else {
      const pieza = activo >= 1 && activo <= 8 ? activo : (activo > 8 ? 8 : 0);
      txt = `PIEZA <b>${String(pieza).padStart(2, '0')}</b> / 08<span class="l-sec"> · SECUENCIA ${String(fotograma).padStart(3, '0')} / 150</span>`;
    }
    if (txt !== ultimaLectura) { lectura.innerHTML = txt; ultimaLectura = txt; }
  }

  // ---------- 7. Arranque: GSAP + ScrollTrigger + Lenis ----------
  function iniciar() {
    ajustarLienzo();
    const tieneGsap = window.gsap && window.ScrollTrigger;
    if (tieneGsap) {
      gsap.registerPlugin(ScrollTrigger);
      ScrollTrigger.create({
        trigger: recorrido, start: 'top top', end: 'bottom bottom',
        onUpdate: (st) => aplicar(st.progress),
        onRefresh: (st) => aplicar(st.progress),
      });
      // Lenis suaviza la rueda del mouse; con movimiento reducido no se activa.
      if (window.Lenis && !reducir) {
        const lenis = new Lenis({ autoRaf: false, anchors: true, lerp: 0.1 });
        lenis.on('scroll', ScrollTrigger.update);
        gsap.ticker.add((t) => lenis.raf(t * 1000));   // GSAP da segundos, Lenis quiere ms
        gsap.ticker.lagSmoothing(0);
      }
    } else {
      // Plan B sin librerías: calcular el progreso a mano.
      const alScroll = () => {
        const r = recorrido.getBoundingClientRect();
        aplicar(Math.min(1, Math.max(0, -r.top / (r.height - window.innerHeight))));
      };
      addEventListener('scroll', alScroll, { passive: true });
      alScroll();
    }
    aplicar(0);
  }

  // En el celular, la barra del navegador aparece y desaparece al bajar y eso cambia SOLO el alto.
  // Si volviéramos a medir la pista ahí, la torre saltaría de una pieza a otra.
  const tactil = window.matchMedia('(pointer: coarse)').matches;
  let anchoPrevio = window.innerWidth;
  let espera;
  addEventListener('resize', () => {
    if (tactil && window.innerWidth === anchoPrevio) return;
    anchoPrevio = window.innerWidth;
    clearTimeout(espera);
    espera = setTimeout(() => {
      medirPista();
      ajustarLienzo();
      colocarCota(activo);
      if (window.ScrollTrigger) ScrollTrigger.refresh(); else aplicar(0);
    }, 150);
  });

  // Las fuentes cambian el ancho de la etiqueta de la cota: recolocar cuando estén listas.
  document.fonts?.ready.then(() => colocarCota(activo));

  // Ojo: NO esperar al evento "load": ese espera también a los 150 fotogramas que estamos bajando.
  // Con "defer" el HTML ya está listo cuando corre este archivo, así que arrancamos de una.
  iniciar();
})();
