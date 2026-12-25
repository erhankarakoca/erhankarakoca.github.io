/* Loads Three.js for the home page's 3D scene and tells home.js when it is ready, or that it cannot be loaded. */
import("/assets/vendor/three-0.170.0/three.module.min.js").then(m=>{window.THREE=m;dispatchEvent(new Event("three-ready"));},()=>dispatchEvent(new Event("three-failed")));
