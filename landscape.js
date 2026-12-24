import * as THREE from 'three';
import {makeWorld,floorY} from './world.js';
const scene=new THREE.Scene(),renderer=new THREE.WebGLRenderer({antialias:true,canvas:document.getElementById('game')});renderer.setSize(innerWidth,innerHeight);renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFShadowMap;
const camera=new THREE.PerspectiveCamera(53,innerWidth/innerHeight,.07,550);
const world=makeWorld(scene);world.update(0,0,0);camera.position.set(0,3.32,4.5);camera.lookAt(0,2.39,0);renderer.render(scene,camera);console.log('draws',renderer.info.render.calls,renderer.info.render.triangles);window.ready=true;
