// Build input for vendor/three/three-r187.min.js (three@0.187.0, MIT). Only what the model3d and scene3d visuals use.
// Rebuild (pinned): npm i --ignore-scripts --save-exact three@0.187.0 esbuild@0.28.2 &&
//   esbuild build-entry.js --bundle --minify --format=iife --legal-comments=none --target=chrome120 --outfile=three-r187.min.js
// Built 2026-12-07 with three@0.187.0 + esbuild@0.28.2 (added scene3d exports): sha256 cb17eaf3885f0dcd77d80698d280f6d1b070134bbfd84d73dfa3db417fe1d29c
import { BoxGeometry, CylinderGeometry, ConeGeometry, SphereGeometry, IcosahedronGeometry, TorusGeometry, RingGeometry, ExtrudeGeometry, Shape,
  MeshToonMaterial, MeshLambertMaterial, DataTexture, CanvasTexture, RedFormat, NearestFilter, LinearFilter, Fog, InstancedMesh, OrthographicCamera,
  PCFSoftShadowMap, PointLight, CatmullRomCurve3, DynamicDrawUsage, WebGLRenderer, Scene, PerspectiveCamera, Group, Mesh, MeshStandardMaterial, MeshBasicMaterial, ShadowMaterial,
  LineBasicMaterial, LineSegments, EdgesGeometry, PlaneGeometry, CircleGeometry, DirectionalLight, HemisphereLight, AmbientLight, Color,
  Vector3, Vector2, Box3, Plane, Quaternion, Euler, Matrix4, Sphere, SRGBColorSpace, PCFShadowMap, VSMShadowMap, Raycaster, BackSide, FrontSide, DoubleSide,
  NoToneMapping, MathUtils, BufferGeometry, Float32BufferAttribute, Object3D, REVISION } from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { LineSegments2 } from 'three/examples/jsm/lines/LineSegments2.js';
import { LineSegmentsGeometry } from 'three/examples/jsm/lines/LineSegmentsGeometry.js';
import { LineMaterial } from 'three/examples/jsm/lines/LineMaterial.js';
window.THREE = { BoxGeometry, CylinderGeometry, ConeGeometry, SphereGeometry, IcosahedronGeometry, TorusGeometry, RingGeometry, ExtrudeGeometry, Shape,
  MeshToonMaterial, MeshLambertMaterial, DataTexture, CanvasTexture, RedFormat, NearestFilter, LinearFilter, Fog, InstancedMesh, OrthographicCamera,
  PCFSoftShadowMap, PointLight, CatmullRomCurve3, DynamicDrawUsage, WebGLRenderer, Scene, PerspectiveCamera, Group, Mesh, MeshStandardMaterial, MeshBasicMaterial, ShadowMaterial,
  LineBasicMaterial, LineSegments, EdgesGeometry, PlaneGeometry, CircleGeometry, DirectionalLight, HemisphereLight, AmbientLight, Color,
  Vector3, Vector2, Box3, Plane, Quaternion, Euler, Matrix4, Sphere, SRGBColorSpace, PCFShadowMap, VSMShadowMap, Raycaster, BackSide, FrontSide, DoubleSide,
  NoToneMapping, MathUtils, BufferGeometry, Float32BufferAttribute, Object3D, REVISION, GLTFLoader, mergeGeometries, LineSegments2, LineSegmentsGeometry, LineMaterial };
