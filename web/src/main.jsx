import React from 'react';
import { createRoot } from 'react-dom/client';
import { Header } from './ui';
import { Styles } from './Styles';
import { CineLex } from './CineLex';
import './atlas.css';

const page = document.body.dataset.page;

createRoot(document.getElementById('root')).render(
  <>
    <Header page={page}/>
    {page === 'cinelex' ? <CineLex/> : <Styles/>}
  </>,
);
