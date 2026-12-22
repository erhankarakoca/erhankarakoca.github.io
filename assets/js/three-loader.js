/* Loads Three.js for the home page's 3D scene and tells home.js when it is ready. */
import * as THREE from "/assets/vendor/three-0.170.0/three.module.min.js";
window.THREE=THREE;dispatchEvent(new Event("three-ready"));
