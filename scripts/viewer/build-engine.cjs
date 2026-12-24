// Maintainers only. The checked-in offline runtime is used for generation; no npm at runtime.
// Build with three 0.170.0 and esbuild 0.25.12 available in node_modules or NODE_PATH.
const esbuild=require('esbuild'),fs=require('node:fs'),path=require('node:path')
const root=__dirname, paths=(process.env.NODE_PATH||'').split(path.delimiter).filter(Boolean)
const code=[
"export {WebGLRenderer,Scene,Color,PerspectiveCamera,Vector3,Box3,HemisphereLight,DirectionalLight,Mesh,PlaneGeometry,ShadowMaterial,CanvasTexture,EquirectangularReflectionMapping,SRGBColorSpace,ACESFilmicToneMapping,AgXToneMapping,PCFSoftShadowMap,MathUtils,Spherical,Raycaster,Vector2,MeshStandardMaterial,TextureLoader,Matrix4,LinearFilter,FogExp2,DoubleSide,PMREMGenerator,LinearSRGBColorSpace} from 'three';",
"export {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';",
"export {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js';"
].join('\n')
const result=esbuild.buildSync({stdin:{contents:code,resolveDir:root},platform:'browser',format:'iife',
  globalName:'Campus3D',bundle:true,write:false,minify:true,target:'es2021',legalComments:'inline',nodePaths:paths})
const three=path.resolve(path.dirname(require.resolve('three')),'..')
const version=JSON.parse(fs.readFileSync(path.join(three,'package.json'))).version
if (version!=='0.170.0')throw Error('Use the pinned tested Three.js 0.170.0 runtime')
fs.writeFileSync(path.join(root,'engine.min.js'),result.outputFiles[0].text)
fs.copyFileSync(path.join(three,'LICENSE'),path.join(root,'THREE-LICENSE.txt'))
console.log('Three.js',version,'bundle',result.outputFiles[0].contents.length)
