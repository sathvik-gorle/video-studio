// Build input for vendor/three/three-r187.min.js (three@0.187.0, MIT). Only what the model3d visual uses.
// Rebuild (pinned): npm i --ignore-scripts --save-exact three@0.187.0 esbuild@0.28.2 &&
//   esbuild build-entry.js --bundle --minify --format=iife --legal-comments=none --target=chrome120 --outfile=three-r187.min.js
import { WebGLRenderer, Scene, PerspectiveCamera, Group, Mesh, MeshStandardMaterial, MeshBasicMaterial, ShadowMaterial,
  LineBasicMaterial, LineSegments, EdgesGeometry, PlaneGeometry, CircleGeometry, DirectionalLight, HemisphereLight, AmbientLight, Color,
  Vector3, Vector2, Box3, Plane, Quaternion, Euler, Matrix4, Sphere, SRGBColorSpace, PCFShadowMap, VSMShadowMap, Raycaster, BackSide, FrontSide, DoubleSide,
  NoToneMapping, MathUtils, BufferGeometry, Float32BufferAttribute, Object3D, REVISION } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { LineSegments2 } from 'three/examples/jsm/lines/LineSegments2.js';
import { LineSegmentsGeometry } from 'three/examples/jsm/lines/LineSegmentsGeometry.js';
import { LineMaterial } from 'three/examples/jsm/lines/LineMaterial.js';
window.THREE = { WebGLRenderer, Scene, PerspectiveCamera, Group, Mesh, MeshStandardMaterial, MeshBasicMaterial, ShadowMaterial,
  LineBasicMaterial, LineSegments, EdgesGeometry, PlaneGeometry, CircleGeometry, DirectionalLight, HemisphereLight, AmbientLight, Color,
  Vector3, Vector2, Box3, Plane, Quaternion, Euler, Matrix4, Sphere, SRGBColorSpace, PCFShadowMap, VSMShadowMap, Raycaster, BackSide, FrontSide, DoubleSide,
  NoToneMapping, MathUtils, BufferGeometry, Float32BufferAttribute, Object3D, REVISION, GLTFLoader, LineSegments2, LineSegmentsGeometry, LineMaterial };
